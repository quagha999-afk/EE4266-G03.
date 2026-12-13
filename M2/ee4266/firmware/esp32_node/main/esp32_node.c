#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdbool.h>
#include <sys/time.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "freertos/queue.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_sntp.h"
#include "nvs_flash.h"
#include "nvs.h"
#include "driver/gpio.h"
#include "cJSON.h"
#include "coap3/coap.h"
#include "lwip/netdb.h"
#define GROUP_ID        "g03"
#define DEV_ID          "esp32-1"
#define RUN_ID          "M2-ACON"

#define WIFI_SSID       "EE4266-g03"
#define WIFI_PASS       "CHANGE_ME"
#define SNTP_SERVER     "10.42.0.1"

#define COAP_GW_HOST    "10.42.0.1"
#define COAP_GW_PORT    "5683"
#define COAP_USE_CON    1          // 1 = CON (RFC 7252), 0 = NON
#define LED_GPIO_PIN    2          // Chỉnh theo chân LED trên bo mạch ESP32-S3
#define CMD_HISTORY_LEN 32

static const char *TAG = "EE4266_M2";
static EventGroupHandle_t s_wifi_event_group;
#define WIFI_CONNECTED_BIT BIT0

typedef struct {
    int32_t boot;
    uint32_t seq;
    int64_t ts_gen_ms;
    float value;
} sample_msg_t;

typedef struct {
    char cmd_id[32];
    char resp_json[160];
} cmd_record_t;

static QueueHandle_t s_sample_queue;
static int32_t s_boot_count = 0;

/* Bộ đếm F2 */
static uint32_t cnt_generated = 0;
static uint32_t cnt_enqueued = 0;
static uint32_t cnt_dropped_src = 0;
static uint32_t cnt_send_ok = 0;
static uint32_t cnt_send_fail = 0;
static UBaseType_t max_q_len = 0;

/* Trạng thái luồng C (F6) */
static int s_led_state = 0;
static int64_t s_last_ver = -1;
static cmd_record_t s_cmd_hist[CMD_HISTORY_LEN];
static int s_cmd_hist_count = 0;
static int s_cmd_hist_next = 0;

/* Biến đồng bộ phản hồi cho từng lần gửi CoAP POST */
static volatile bool s_got_204 = false;
static volatile bool s_got_ack_only = false;

static int64_t get_time_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (int64_t)tv.tv_sec * 1000LL + (tv.tv_usec / 1000LL);
}

static int32_t update_boot_counter(void) {
    nvs_handle_t my_handle;
    int32_t boot = 0;
    if (nvs_open("storage", NVS_READWRITE, &my_handle) == ESP_OK) {
        nvs_get_i32(my_handle, "boot", &boot);
        boot++;
        nvs_set_i32(my_handle, "boot", boot);
        nvs_commit(my_handle);
        nvs_close(my_handle);
    }
    return boot;
}

static void wifi_event_handler(void *arg, esp_event_base_t event_base, int32_t event_id, void *event_data) {
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
        ESP_LOGW(TAG, "Mat Wi-Fi, dang ket noi lai...");
        esp_wifi_connect();
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *event = (ip_event_got_ip_t *)event_data;
        ESP_LOGI(TAG, "Da nhan IP: " IPSTR, IP2STR(&event->ip_info.ip));
        xEventGroupSetBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
    }
}

static void wifi_init_sta(void) {
    s_wifi_event_group = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, &wifi_event_handler, NULL, NULL));

    wifi_config_t wifi_config = {
        .sta = {
            .ssid = WIFI_SSID,
            .password = WIFI_PASS,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_config));
    ESP_ERROR_CHECK(esp_wifi_start());

    xEventGroupWaitBits(s_wifi_event_group, WIFI_CONNECTED_BIT, pdFALSE, pdTRUE, portMAX_DELAY);
}

static void sync_sntp_once(void) {
    ESP_LOGI(TAG, "Dang dong bo SNTP voi %s...", SNTP_SERVER);
    esp_sntp_setoperatingmode(SNTP_OPMODE_POLL);
    esp_sntp_setservername(0, SNTP_SERVER);
    esp_sntp_set_sync_interval(3600000);
    esp_sntp_init();

    int retry = 0;
    while (sntp_get_sync_status() == SNTP_SYNC_STATUS_RESET && ++retry < 20) {
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    ESP_LOGI(TAG, "SNTP xong! t_now=%lld ms", get_time_ms());
}

/* Handler nhận phản hồi từ Bridge cho POST /telemetry */
static coap_response_t response_handler(coap_session_t *session,
                                        const coap_pdu_t *sent,
                                        const coap_pdu_t *received,
                                        const coap_mid_t mid) {
    (void)session;
    (void)sent;
    (void)mid;
    coap_pdu_code_t code = coap_pdu_get_code(received);
    if (code == COAP_RESPONSE_CODE_CHANGED) {
        s_got_204 = true;
    } else if (code == COAP_EMPTY_CODE) {
        s_got_ack_only = true;
    }
    return COAP_RESPONSE_OK;
}

/* CoAP Server: GET /time (F1) */
static void hnd_get_time(coap_resource_t *resource, coap_session_t *session,
                         const coap_pdu_t *request, const coap_string_t *query,
                         coap_pdu_t *response) {
    (void)resource; (void)session; (void)request; (void)query;
    char buf[64];
    int len = snprintf(buf, sizeof(buf), "{\"t_esp\":%lld}", get_time_ms());
    coap_pdu_set_code(response, COAP_RESPONSE_CODE_CONTENT);
    coap_add_data(response, len, (const uint8_t *)buf);
}

/* CoAP Server: PUT /actuator/led (F6 & Mục 5.3) */
static void hnd_put_led(coap_resource_t *resource, coap_session_t *session,
                        const coap_pdu_t *request, const coap_string_t *query,
                        coap_pdu_t *response) {
    (void)resource; (void)session; (void)query;
    size_t data_len = 0;
    const uint8_t *data = NULL;
    coap_get_data(request, &data_len, &data);

    char *raw = strndup((const char *)data, data_len);
    cJSON *root = raw ? cJSON_Parse(raw) : NULL;
    free(raw);

    if (!root) {
        coap_pdu_set_code(response, COAP_RESPONSE_CODE_BAD_REQUEST);
        return;
    }

    const cJSON *j_cmd = cJSON_GetObjectItem(root, "cmd_id");
    const cJSON *j_ver = cJSON_GetObjectItem(root, "ver");
    const cJSON *j_ts  = cJSON_GetObjectItem(root, "ts");
    const cJSON *j_ttl = cJSON_GetObjectItem(root, "ttl_ms");
    const cJSON *j_led = cJSON_GetObjectItem(root, "led");

    const char *cmd_id = cJSON_IsString(j_cmd) ? j_cmd->valuestring : "";
    int64_t ver = cJSON_IsNumber(j_ver) ? (int64_t)j_ver->valuedouble : 0;
    int64_t ts  = cJSON_IsNumber(j_ts)  ? (int64_t)j_ts->valuedouble  : 0;
    int64_t ttl = cJSON_IsNumber(j_ttl) ? (int64_t)j_ttl->valuedouble : 10000;
    int led_req = cJSON_IsNumber(j_led) ? j_led->valueint : s_led_state;

    /* 1. Kiểm tra trùng trong 32 cmd_id gần nhất */
    for (int i = 0; i < s_cmd_hist_count; i++) {
        if (strcmp(s_cmd_hist[i].cmd_id, cmd_id) == 0) {
            coap_pdu_set_code(response, COAP_RESPONSE_CODE_CHANGED);
            coap_add_data(response, strlen(s_cmd_hist[i].resp_json),
                          (const uint8_t *)s_cmd_hist[i].resp_json);
            cJSON_Delete(root);
            return;
        }
    }

    int64_t t_now = get_time_ms();
    const char *status = "applied";
    if (ver <= s_last_ver) {
        status = "stale";
    } else if (ts > 0 && (t_now - ts) > ttl) {
        status = "expired";
    } else {
        /* Thực thi bật/tắt LED trước khi trả 2.04 */
        s_led_state = (led_req != 0) ? 1 : 0;
        gpio_set_level(LED_GPIO_PIN, s_led_state);
        s_last_ver = ver;
    }

    char resp_buf[160];
    snprintf(resp_buf, sizeof(resp_buf),
             "{\"cmd_id\":\"%s\",\"ver\":%lld,\"led\":%d,\"status\":\"%s\",\"t_applied\":%lld}",
             cmd_id, ver, s_led_state, status, t_now);

    /* Lưu vào ring buffer 32 cmd_id */
    strncpy(s_cmd_hist[s_cmd_hist_next].cmd_id, cmd_id, sizeof(s_cmd_hist[0].cmd_id) - 1);
    strncpy(s_cmd_hist[s_cmd_hist_next].resp_json, resp_buf, sizeof(s_cmd_hist[0].resp_json) - 1);
    s_cmd_hist_next = (s_cmd_hist_next + 1) % CMD_HISTORY_LEN;
    if (s_cmd_hist_count < CMD_HISTORY_LEN) s_cmd_hist_count++;

    ESP_LOGI(TAG, "CMD led -> %s", resp_buf);
    coap_pdu_set_code(response, COAP_RESPONSE_CODE_CHANGED);
    coap_add_data(response, strlen(resp_buf), (const uint8_t *)resp_buf);
    cJSON_Delete(root);
}

static void sensor_gen_task(void *pvParameters) {
    (void)pvParameters;
    uint32_t seq = 0;
    TickType_t xLastWakeTime = xTaskGetTickCount();

    while (1) {
        vTaskDelayUntil(&xLastWakeTime, pdMS_TO_TICKS(1000));
        seq++;
        cnt_generated++;

        sample_msg_t msg = {
            .boot = s_boot_count,
            .seq = seq,
            .ts_gen_ms = get_time_ms(),
            .value = 27.0f + (seq % 10) * 0.1f,
        };

        if (xQueueSend(s_sample_queue, &msg, 0) == pdTRUE) {
            cnt_enqueued++;
            UBaseType_t q_len = uxQueueMessagesWaiting(s_sample_queue);
            if (q_len > max_q_len) max_q_len = q_len;
        } else {
            cnt_dropped_src++;
        }
    }
}

static void coap_worker_task(void *pvParameters) {
    (void)pvParameters;
    coap_startup();

    coap_address_t listen_addr;
    coap_address_init(&listen_addr);
    listen_addr.addr.sin.sin_family = AF_INET;
    listen_addr.addr.sin.sin_port = htons(COAP_DEFAULT_PORT);
    listen_addr.addr.sin.sin_addr.s_addr = htonl(INADDR_ANY);

    coap_context_t *ctx = coap_new_context(&listen_addr);
    coap_register_response_handler(ctx, response_handler);

    coap_resource_t *r_time = coap_resource_init(coap_make_str_const("time"), 0);
    coap_register_handler(r_time, COAP_REQUEST_GET, hnd_get_time);
    coap_add_resource(ctx, r_time);

    coap_resource_t *r_led = coap_resource_init(coap_make_str_const("actuator/led"), 0);
    coap_register_handler(r_led, COAP_REQUEST_PUT, hnd_put_led);
    coap_add_resource(ctx, r_led);

    coap_address_t dst_addr;
    coap_address_init(&dst_addr);
    struct addrinfo hints = { .ai_family = AF_INET, .ai_socktype = SOCK_DGRAM };
    struct addrinfo *res = NULL;
    getaddrinfo(COAP_GW_HOST, COAP_GW_PORT, &hints, &res);
    memcpy(&dst_addr.addr.sin, res->ai_addr, sizeof(struct sockaddr_in));
    dst_addr.size = sizeof(struct sockaddr_in);
    freeaddrinfo(res);

    sample_msg_t msg;
    char payload[160];

    while (1) {
        /* Phục vụ CoAP server (/time, /actuator/led) trong lúc chờ mẫu mới */
        coap_io_process(ctx, 50);

        if (xQueueReceive(s_sample_queue, &msg, 0) == pdTRUE) {
            snprintf(payload, sizeof(payload),
                     "{\"run\":\"%s\",\"dev\":\"%s\",\"boot\":%ld,\"seq\":%lu,\"ts\":%lld,\"v\":%.1f}",
                     RUN_ID, DEV_ID, msg.boot, msg.seq, msg.ts_gen_ms, msg.value);

            coap_session_t *session = coap_new_client_session(ctx, NULL, &dst_addr, COAP_PROTO_UDP);
            coap_pdu_t *pdu = coap_new_pdu(COAP_USE_CON ? COAP_MESSAGE_CON : COAP_MESSAGE_NON,
                                           COAP_REQUEST_CODE_POST, session);

            uint8_t token[4];
            size_t token_len = sizeof(token);
            coap_session_new_token(session, &token_len, token);
            coap_add_token(pdu, token_len, token);

            coap_optlist_t *optlist = NULL;
            coap_insert_optlist(&optlist,
                                 coap_new_optlist(COAP_OPTION_URI_PATH, 9, (const uint8_t *)"telemetry"));
            coap_add_optlist_pdu(pdu, &optlist);
            coap_delete_optlist(optlist);
            coap_add_data(pdu, strlen(payload), (const uint8_t *)payload);

            s_got_204 = false;
            s_got_ack_only = false;
            int64_t t_send_start = get_time_ms();
            coap_send(session, pdu);

            if (COAP_USE_CON) {
                /* Chờ 2.04 (tối đa qua các lần retransmit RFC 7252) */
                int64_t deadline = get_time_ms() + 15000;
                while (!s_got_204 && get_time_ms() < deadline) {
                    coap_io_process(ctx, 100);
                }
                if (s_got_204) {
                    cnt_send_ok++;
                    ESP_LOGI(TAG, "CON seq=%lu | t_gen=%lld | t_start=%lld | t_done=%lld (2.04) | ok=%lu fail=%lu",
                             msg.seq, msg.ts_gen_ms, t_send_start, get_time_ms(), cnt_send_ok, cnt_send_fail);
                } else {
                    cnt_send_fail++;
                    ESP_LOGW(TAG, "CON seq=%lu FAIL (khong nhan 2.04) | ok=%lu fail=%lu",
                             msg.seq, cnt_send_ok, cnt_send_fail);
                }
            } else {
                coap_io_process(ctx, 20);
                cnt_send_ok++;
                ESP_LOGI(TAG, "NON seq=%lu | t_gen=%lld | t_start=%lld | gen=%lu",
                         msg.seq, msg.ts_gen_ms, t_send_start, cnt_generated);
            }

            coap_session_release(session);
        }
    }
}

void app_main(void) {
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    gpio_reset_pin(LED_GPIO_PIN);
    gpio_set_direction(LED_GPIO_PIN, GPIO_MODE_OUTPUT);
    gpio_set_level(LED_GPIO_PIN, 0);

    s_boot_count = update_boot_counter();
    ESP_LOGI(TAG, "Khoi dong M2! Boot counter = %ld", s_boot_count);

    s_sample_queue = xQueueCreate(50, sizeof(sample_msg_t));

    wifi_init_sta();
    sync_sntp_once();

    xTaskCreate(sensor_gen_task, "sensor_gen", 4096, NULL, 5, NULL);
    xTaskCreate(coap_worker_task, "coap_worker", 8192, NULL, 5, NULL);
}
