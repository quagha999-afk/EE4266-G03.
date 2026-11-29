#include <stdio.h>
#include <string.h>
#include <time.h>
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
#include "mqtt_client.h"


#define GROUP_ID        "g03"
#define DEV_ID          "esp32-1"
#define RUN_ID          "M1-test"

#define WIFI_SSID       "EE4266-g03"
#define WIFI_PASS       "YOUR_WIFI_PASSWORD"
#define SNTP_SERVER     "10.42.0.1"
#define MQTT_BROKER_URI "mqtt://192.168.100.2:1883"

#define TEST_MQTT_QOS   1
#define MQTT_KEEPALIVE  10  
// ================================================================

static const char *TAG = "EE4266_M1";
static EventGroupHandle_t s_wifi_event_group;
#define WIFI_CONNECTED_BIT BIT0

typedef struct {
    int32_t boot;
    uint32_t seq;
    int64_t ts_gen_ms;
    float value;
} sample_msg_t;

static QueueHandle_t s_sample_queue;
static esp_mqtt_client_handle_t s_mqtt_client = NULL;
static bool s_mqtt_connected = false;
static int32_t s_boot_count = 0;


static uint32_t cnt_generated = 0;
static uint32_t cnt_enqueued = 0;
static uint32_t cnt_dropped_src = 0;
static uint32_t cnt_send_ok = 0;
static uint32_t cnt_send_fail = 0;
static UBaseType_t max_q_len = 0;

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
        ESP_LOGW(TAG, "Mat ket noi Wi-Fi, dang ket noi lai...");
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
            .threshold.authmode = WIFI_AUTH_WEP,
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
    esp_sntp_set_sync_interval(3600000); // �?t chu k? 1 gi? �? kh�ng nh?y �?ng h? l�c �o
    esp_sntp_init();

    int retry = 0;
    while (sntp_get_sync_status() == SNTP_SYNC_STATUS_RESET && ++retry < 20) {
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    ESP_LOGI(TAG, "SNTP da dong bo xong! Thoi gian hien tai (ms): %lld", get_time_ms());
}


static void mqtt_event_handler(void *handler_args, esp_event_base_t base, int32_t event_id, void *event_data) {
    esp_mqtt_event_handle_t event = event_data;
    char status_topic[64];
    snprintf(status_topic, sizeof(status_topic), "ee4266/%s/%s/status", GROUP_ID, DEV_ID);

    switch ((esp_mqtt_event_id_t)event_id) {
        case MQTT_EVENT_CONNECTED:
            s_mqtt_connected = true;
            ESP_LOGI(TAG, "MQTT da ket noi Broker! Gui status=online (retained=1)");
            esp_mqtt_client_publish(s_mqtt_client, status_topic, "online", 0, 1, 1);
            break;
        case MQTT_EVENT_DISCONNECTED:
            s_mqtt_connected = false;
            ESP_LOGW(TAG, "MQTT ngat ket noi!");
            break;
        case MQTT_EVENT_PUBLISHED:
            cnt_send_ok++;
            ESP_LOGI(TAG, "Da nhan xac nhan PUBACK/PUBCOMP (msg_id=%d, t_done=%lld)", event->msg_id, get_time_ms());
            break;
        default:
            break;
    }
}

static void mqtt_app_start(void) {
    char lwt_topic[64];
    char client_id[32];
    snprintf(lwt_topic, sizeof(lwt_topic), "ee4266/%s/%s/status", GROUP_ID, DEV_ID);
    snprintf(client_id, sizeof(client_id), "%s-%s", GROUP_ID, DEV_ID);

    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.uri = MQTT_BROKER_URI,
        .credentials.client_id = client_id,
        .session.keepalive = MQTT_KEEPALIVE,
        .session.disable_clean_session = true, // Clean Session = 0
        .session.last_will = {
            .topic = lwt_topic,
            .msg = "offline",
            .msg_len = 7,
            .qos = 1,
            .retain = 1,
        },
    };
    s_mqtt_client = esp_mqtt_client_init(&mqtt_cfg);
    esp_mqtt_client_register_event(s_mqtt_client, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL);
    esp_mqtt_client_start(s_mqtt_client);
}

static void sensor_gen_task(void *pvParameters) {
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
            .value = 27.0f + (seq % 10) * 0.1f, // Gi� tr? gi? l?p h?p l?
        };

        if (xQueueSend(s_sample_queue, &msg, 0) == pdTRUE) {
            cnt_enqueued++;
            UBaseType_t q_len = uxQueueMessagesWaiting(s_sample_queue);
            if (q_len > max_q_len) max_q_len = q_len;
        } else {
            cnt_dropped_src++;
            ESP_LOGW(TAG, "Hang doi day! Bo mau seq=%lu", seq);
        }
    }
}


static void mqtt_sender_task(void *pvParameters) {
    sample_msg_t msg;
    char topic[64];
    char payload[160];
    snprintf(topic, sizeof(topic), "ee4266/%s/%s/sensor/temp", GROUP_ID, DEV_ID);

    while (1) {
        if (xQueueReceive(s_sample_queue, &msg, portMAX_DELAY) == pdTRUE) {
            snprintf(payload, sizeof(payload),
                     "{\"run\":\"%s\",\"dev\":\"%s\",\"boot\":%ld,\"seq\":%lu,\"ts\":%lld,\"v\":%.1f}",
                     RUN_ID, DEV_ID, msg.boot, msg.seq, msg.ts_gen_ms, msg.value);

            int64_t t_send_start = get_time_ms();
            int msg_id = esp_mqtt_client_publish(s_mqtt_client, topic, payload, 0, TEST_MQTT_QOS, 0);
            if (msg_id < 0) {
                cnt_send_fail++;
            } else if (TEST_MQTT_QOS == 0) {
                cnt_send_ok++;
            }

            ESP_LOGI(TAG, "Gui seq=%lu | t_gen=%lld | t_send_start=%lld | gen=%lu ok=%lu fail=%lu",
                     msg.seq, msg.ts_gen_ms, t_send_start, cnt_generated, cnt_send_ok, cnt_send_fail);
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

    s_boot_count = update_boot_counter();
    ESP_LOGI(TAG, "Khoi dong he thong! Boot counter = %ld", s_boot_count);

    s_sample_queue = xQueueCreate(50, sizeof(sample_msg_t));

    wifi_init_sta();
    sync_sntp_once();
    mqtt_app_start();

    xTaskCreate(sensor_gen_task, "sensor_gen", 4096, NULL, 5, NULL);
    xTaskCreate(mqtt_sender_task, "mqtt_sender", 4096, NULL, 5, NULL);
}
