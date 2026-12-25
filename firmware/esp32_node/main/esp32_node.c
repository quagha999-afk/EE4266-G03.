#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdbool.h>
#include <stdint.h>
#include <inttypes.h>
#include <sys/time.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"

#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_sntp.h"
#include "nvs_flash.h"
#include "nvs.h"
#include "driver/gpio.h"
#include "cJSON.h"
#include "mqtt_client.h"
#include "coap3/coap.h"
#include "lwip/netdb.h"

#if __has_include("wifi_secrets.h")
#include "wifi_secrets.h"
#endif

#ifndef WIFI_SSID
#define WIFI_SSID "EE4266-g03"
#endif
#ifndef WIFI_PASS
#define WIFI_PASS "CHANGE_ME"
#endif

#define GROUP_ID                "g03"
#define DEV_ID                  "esp32-1"
#define SNTP_SERVER             "10.42.0.1"
#define SNTP_INTERVAL_MS        3600000

#define COAP_GW_HOST            "10.42.0.1"
#define COAP_GW_PORT            "5683"
#define COAP_ACK_TIMEOUT_SEC    2
#define COAP_MAX_RETRANSMIT_VAL 4
#define COAP_NSTART_VAL         1
/* > RFC 7252 MAX_TRANSMIT_WAIT (~93 s voi ACK_TIMEOUT=2 s, MAX_RETRANSMIT=4) */
#define COAP_SAFETY_TIMEOUT_MS  100000

#define MQTT_BROKER_URI         "mqtt://192.168.100.2:1883"
#define MQTT_CLIENT_ID          GROUP_ID "-" DEV_ID
#define DEFAULT_KEEPALIVE_S     30
#define DEFAULT_RETRANSMIT_MS   10000

#ifndef CONFIG_MQTT_OUTBOX_EXPIRED_TIMEOUT_MS
#define CONFIG_MQTT_OUTBOX_EXPIRED_TIMEOUT_MS 360000
#endif

#define LED_GPIO_PIN            2
#define SAMPLE_QUEUE_LEN        64
#define CMD_HISTORY_LEN         32
#define MQTT_INFLIGHT_LEN       210
#define MQTT_EARLY_DONE_LEN     16
#define RUN_ID_MAX_LEN          48

static const char *TAG = "EE4266_NODE";
static EventGroupHandle_t s_wifi_event_group;
#define WIFI_CONNECTED_BIT BIT0

typedef enum {
    MODE_IDLE = 0,
    MODE_A_CON,
    MODE_A_NON,
    MODE_B_Q0,
    MODE_B_Q1,
    MODE_B_Q2,
    MODE_C,
} node_mode_t;

typedef enum {
    PHASE_IDLE = 0,
    PHASE_WARMUP,
    PHASE_RUN,
} run_phase_t;

typedef struct {
    char run[RUN_ID_MAX_LEN];
    int32_t boot;
    uint32_t seq;
    int64_t ts_gen_ms;
    float value;
    node_mode_t mode;
    bool is_warmup;
} sample_msg_t;

typedef struct {
    char cmd_id[48];
    int64_t ver;
    int led;
    int64_t t_applied;
} cmd_record_t;

typedef struct {
    bool used;
    int msg_id;
    uint32_t seq;
    int64_t ts_gen_ms;
    int64_t t_send_start;
    bool is_warmup;
} mqtt_inflight_t;

static QueueHandle_t s_sample_queue;
static SemaphoreHandle_t s_state_mux;
static SemaphoreHandle_t s_inflight_mux;

static int32_t s_boot_count = 0;

/* F1: Theo doi dong bo SNTP */
static volatile uint32_t s_sntp_sync_count = 0;
static volatile int64_t s_last_sntp_ms = 0;

/* Cau hinh & trang thai luot chay (bao ve boi s_state_mux) */
static node_mode_t s_mode = MODE_IDLE;
static run_phase_t s_phase = PHASE_IDLE;
static char s_run_id[RUN_ID_MAX_LEN] = "idle";
static uint32_t s_target_samples = 200;
static uint32_t s_interval_ms = 1000;
static uint32_t s_warmup_target = 10;
static uint32_t s_warmup_seq = 0;
static uint32_t s_gen_seq = 0;
static bool s_gen_finished = false;
static bool s_timer_reset_req = false;
static volatile bool s_abort_current = false;

/* Bo dem F2 (bao ve boi s_state_mux) */
static uint32_t cnt_generated = 0;
static uint32_t cnt_enqueued = 0;
static uint32_t cnt_dropped_src = 0;
static uint32_t cnt_send_ok = 0;
static uint32_t cnt_send_fail = 0;
static UBaseType_t max_q_len = 0;

/* Cau hinh & trang thai MQTT luong B (F3) */
static esp_mqtt_client_handle_t s_mqtt_client = NULL;
static volatile bool s_mqtt_connected = false;
static int s_active_keep_alive_s = 0;
static int s_active_retransmit_ms = 0;
static int s_target_keep_alive_s = DEFAULT_KEEPALIVE_S;
static int s_target_retransmit_ms = DEFAULT_RETRANSMIT_MS;
static bool s_target_mqtt_enabled = false;
static bool s_mqtt_cmd_pending = false;

static mqtt_inflight_t s_mqtt_inflight[MQTT_INFLIGHT_LEN];
static int s_early_done_ids[MQTT_EARLY_DONE_LEN];
static int s_early_done_count = 0;

/* Trang thai luong C (F6) */
static int s_led_state = 0;
static int64_t s_last_ver = -1;
static cmd_record_t s_cmd_hist[CMD_HISTORY_LEN];
static int s_cmd_hist_count = 0;
static int s_cmd_hist_next = 0;

/* Trang thai giao dich CoAP client hien tai (F4, NSTART=1) */
static coap_session_t *s_coap_session = NULL;
static volatile bool s_awaiting_resp = false;
static volatile bool s_got_204 = false;
static volatile bool s_got_ack_only = false;
static volatile bool s_got_nack = false;
static volatile int s_last_nack_reason = 0;
static volatile int s_last_resp_code = 0;
static uint32_t s_cur_seq = 0;
static coap_mid_t s_cur_mid = COAP_INVALID_MID;
static uint8_t s_cur_token[8];
static size_t s_cur_token_len = 0;

static int64_t get_time_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (int64_t)tv.tv_sec * 1000LL + (tv.tv_usec / 1000LL);
}

static const char *mode_to_str(node_mode_t m) {
    switch (m) {
        case MODE_A_CON: return "A-CON";
        case MODE_A_NON: return "A-NON";
        case MODE_B_Q0:  return "B-Q0";
        case MODE_B_Q1:  return "B-Q1";
        case MODE_B_Q2:  return "B-Q2";
        case MODE_C:     return "C";
        default:         return "IDLE";
    }
}

static const char *phase_to_str(run_phase_t p) {
    switch (p) {
        case PHASE_WARMUP: return "warmup";
        case PHASE_RUN:    return "run";
        default:           return "idle";
    }
}

static bool str_to_mode(const char *s, node_mode_t *out) {
    if (!s || !out) return false;
    if (strcmp(s, "A-CON") == 0) { *out = MODE_A_CON; return true; }
    if (strcmp(s, "A-NON") == 0) { *out = MODE_A_NON; return true; }
    if (strcmp(s, "B-Q0") == 0)  { *out = MODE_B_Q0;  return true; }
    if (strcmp(s, "B-Q1") == 0)  { *out = MODE_B_Q1;  return true; }
    if (strcmp(s, "B-Q2") == 0)  { *out = MODE_B_Q2;  return true; }
    if (strcmp(s, "C") == 0)     { *out = MODE_C;     return true; }
    if (strcmp(s, "IDLE") == 0)  { *out = MODE_IDLE;  return true; }
    return false;
}

static bool is_mqtt_mode(node_mode_t m) {
    return (m == MODE_B_Q0 || m == MODE_B_Q1 || m == MODE_B_Q2);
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

static void log_stats_line(const char *prefix) {
    char run_copy[RUN_ID_MAX_LEN];
    node_mode_t mode_copy;
    run_phase_t phase_copy;
    uint32_t gen, enq, drop, ok, fail;
    unsigned long max_q, cur_q;

    xSemaphoreTake(s_state_mux, portMAX_DELAY);
    strncpy(run_copy, s_run_id, sizeof(run_copy) - 1);
    run_copy[sizeof(run_copy) - 1] = '\0';
    mode_copy = s_mode;
    phase_copy = s_phase;
    gen = cnt_generated;
    enq = cnt_enqueued;
    drop = cnt_dropped_src;
    ok = cnt_send_ok;
    fail = cnt_send_fail;
    max_q = (unsigned long)max_q_len;
    xSemaphoreGive(s_state_mux);

    cur_q = (unsigned long)uxQueueMessagesWaiting(s_sample_queue);
    ESP_LOGI(TAG,
             "%s run=%s mode=%s phase=%s boot=%" PRId32
             " generated=%" PRIu32 " enqueued=%" PRIu32 " dropped_src=%" PRIu32
             " send_ok=%" PRIu32 " send_fail=%" PRIu32
             " max_q_len=%lu q_len=%lu sntp_sync_count=%" PRIu32 " t_ms=%" PRId64,
             prefix, run_copy, mode_to_str(mode_copy), phase_to_str(phase_copy), s_boot_count,
             gen, enq, drop, ok, fail, max_q, cur_q, s_sntp_sync_count, get_time_ms());
}

static void clear_mqtt_inflight(void) {
    xSemaphoreTake(s_inflight_mux, portMAX_DELAY);
    memset(s_mqtt_inflight, 0, sizeof(s_mqtt_inflight));
    s_early_done_count = 0;
    xSemaphoreGive(s_inflight_mux);
}

static void reset_counters_locked(void) {
    cnt_generated = 0;
    cnt_enqueued = 0;
    cnt_dropped_src = 0;
    cnt_send_ok = 0;
    cnt_send_fail = 0;
    max_q_len = 0;
    s_warmup_seq = 0;
    s_gen_seq = 0;
    s_gen_finished = false;
}

static void drain_sample_queue(void) {
    sample_msg_t dummy;
    while (xQueueReceive(s_sample_queue, &dummy, 0) == pdTRUE) {
        /* xoa sach mau cu truoc luot moi */
    }
}

/* ==================== Wi-Fi & SNTP (F1) ==================== */

static void wifi_event_handler(void *arg, esp_event_base_t event_base, int32_t event_id, void *event_data) {
    (void)arg;
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
        ESP_LOGW(TAG, "WIFI_DISCONNECTED t_ms=%" PRId64 ", dang ket noi lai...", get_time_ms());
        esp_wifi_connect();
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *event = (ip_event_got_ip_t *)event_data;
        ESP_LOGI(TAG, "WIFI_GOT_IP ip=" IPSTR " t_ms=%" PRId64,
                 IP2STR(&event->ip_info.ip), get_time_ms());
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

    wifi_config_t wifi_config = { 0 };
    strncpy((char *)wifi_config.sta.ssid, WIFI_SSID, sizeof(wifi_config.sta.ssid) - 1);
    strncpy((char *)wifi_config.sta.password, WIFI_PASS, sizeof(wifi_config.sta.password) - 1);

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_config));
    ESP_ERROR_CHECK(esp_wifi_start());
    /* Tat che do ngu Wi-Fi (modem sleep) de giam RTT/SNTP offset < 10 ms (Muc 6.7) */
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    /* Giam cong suat phat Wi-Fi xuong 11 dBm (44 * 0.25 dBm) de tranh sut ap USB/brownout */
    ESP_ERROR_CHECK(esp_wifi_set_max_tx_power(44));

    xEventGroupWaitBits(s_wifi_event_group, WIFI_CONNECTED_BIT, pdFALSE, pdTRUE, portMAX_DELAY);
}

static void sntp_sync_cb(struct timeval *tv) {
    (void)tv;
    s_sntp_sync_count++;
    s_last_sntp_ms = get_time_ms();
    ESP_LOGI(TAG, "SNTP_SYNC count=%" PRIu32 " t_now=%" PRId64 " ms",
             s_sntp_sync_count, s_last_sntp_ms);
}

static void sync_sntp_once(void) {
    ESP_LOGI(TAG, "Dang dong bo SNTP voi %s (interval=%d ms)...", SNTP_SERVER, SNTP_INTERVAL_MS);
    esp_sntp_setoperatingmode(SNTP_OPMODE_POLL);
    esp_sntp_setservername(0, SNTP_SERVER);
    esp_sntp_set_sync_interval(SNTP_INTERVAL_MS);
    esp_sntp_set_time_sync_notification_cb(sntp_sync_cb);
    esp_sntp_init();

    int retry = 0;
    while (esp_sntp_get_sync_status() != SNTP_SYNC_STATUS_COMPLETED && ++retry < 40) {
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    if (esp_sntp_get_sync_status() == SNTP_SYNC_STATUS_COMPLETED || s_sntp_sync_count > 0) {
        ESP_LOGI(TAG, "SNTP_OK count=%" PRIu32 " t_now=%" PRId64 " ms",
                 s_sntp_sync_count, get_time_ms());
    } else {
        ESP_LOGW(TAG, "SNTP_TIMEOUT sau %d lan thu! t_now=%" PRId64 " ms",
                 retry, get_time_ms());
    }
}

/* ==================== MQTT Client - Luong B (F3) ==================== */

static void mqtt_event_handler(void *handler_args, esp_event_base_t base, int32_t event_id, void *event_data) {
    (void)handler_args;
    (void)base;
    esp_mqtt_event_handle_t event = (esp_mqtt_event_handle_t *)event_data;
    char status_topic[64];
    snprintf(status_topic, sizeof(status_topic), "ee4266/%s/%s/status", GROUP_ID, DEV_ID);

    switch ((esp_mqtt_event_id_t)event_id) {
        case MQTT_EVENT_CONNECTED:
            s_mqtt_connected = true;
            ESP_LOGI(TAG, "MQTT_CONNECTED t_ms=%" PRId64 " session_present=%d",
                     get_time_ms(), event->session_present);
            esp_mqtt_client_publish(event->client, status_topic, "online", 0, 1, 1);
            break;

        case MQTT_EVENT_DISCONNECTED:
            s_mqtt_connected = false;
            ESP_LOGW(TAG, "MQTT_DISCONNECTED t_ms=%" PRId64, get_time_ms());
            break;

        case MQTT_EVENT_PUBLISHED: {
            int64_t t_done = get_time_ms();
            bool found = false;
            mqtt_inflight_t rec = { 0 };
            xSemaphoreTake(s_inflight_mux, portMAX_DELAY);
            for (int i = 0; i < MQTT_INFLIGHT_LEN; i++) {
                if (s_mqtt_inflight[i].used && s_mqtt_inflight[i].msg_id == event->msg_id) {
                    rec = s_mqtt_inflight[i];
                    s_mqtt_inflight[i].used = false;
                    found = true;
                    break;
                }
            }
            if (!found && s_early_done_count < MQTT_EARLY_DONE_LEN) {
                s_early_done_ids[s_early_done_count++] = event->msg_id;
            }
            xSemaphoreGive(s_inflight_mux);

            if (found) {
                if (!rec.is_warmup) {
                    xSemaphoreTake(s_state_mux, portMAX_DELAY);
                    cnt_send_ok++;
                    uint32_t ok = cnt_send_ok, fail = cnt_send_fail;
                    xSemaphoreGive(s_state_mux);
                    ESP_LOGI(TAG,
                             "MQTT_DONE seq=%" PRIu32 " msg_id=%d | t_gen=%" PRId64
                             " | t_start=%" PRId64 " | t_done=%" PRId64
                             " | ok=%" PRIu32 " fail=%" PRIu32,
                             rec.seq, event->msg_id, rec.ts_gen_ms, rec.t_send_start, t_done, ok, fail);
                } else {
                    ESP_LOGI(TAG, "MQTT_WARMUP_DONE seq=%" PRIu32 " msg_id=%d | t_done=%" PRId64,
                             rec.seq, event->msg_id, t_done);
                }
            } else {
                ESP_LOGI(TAG, "MQTT_PUBLISHED msg_id=%d t_done=%" PRId64, event->msg_id, t_done);
            }
            break;
        }

        case MQTT_EVENT_DELETED: {
            int64_t t_now = get_time_ms();
            bool found = false;
            mqtt_inflight_t rec = { 0 };
            xSemaphoreTake(s_inflight_mux, portMAX_DELAY);
            for (int i = 0; i < MQTT_INFLIGHT_LEN; i++) {
                if (s_mqtt_inflight[i].used && s_mqtt_inflight[i].msg_id == event->msg_id) {
                    rec = s_mqtt_inflight[i];
                    s_mqtt_inflight[i].used = false;
                    found = true;
                    break;
                }
            }
            xSemaphoreGive(s_inflight_mux);

            if (found && !rec.is_warmup) {
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_send_fail++;
                xSemaphoreGive(s_state_mux);
            }
            ESP_LOGW(TAG, "MQTT_DELETED seq=%" PRIu32 " msg_id=%d t_ms=%" PRId64,
                     found ? rec.seq : 0, event->msg_id, t_now);
            break;
        }

        case MQTT_EVENT_ERROR:
            ESP_LOGW(TAG, "MQTT_EVENT_ERROR type=%d t_ms=%" PRId64,
                     event->error_handle ? (int)event->error_handle->error_type : -1,
                     get_time_ms());
            break;

        default:
            break;
    }
}

static void mqtt_apply_pending(void) {
    bool pending, enable;
    int ka, rto;

    xSemaphoreTake(s_state_mux, portMAX_DELAY);
    pending = s_mqtt_cmd_pending;
    enable = s_target_mqtt_enabled;
    ka = s_target_keep_alive_s;
    rto = s_target_retransmit_ms;
    s_mqtt_cmd_pending = false;
    xSemaphoreGive(s_state_mux);

    if (!pending) return;

    if (!enable) {
        if (s_mqtt_client) {
            ESP_LOGI(TAG, "MQTT_STOPPING t_ms=%" PRId64, get_time_ms());
            esp_mqtt_client_stop(s_mqtt_client);
            esp_mqtt_client_destroy(s_mqtt_client);
            s_mqtt_client = NULL;
            s_mqtt_connected = false;
            s_active_keep_alive_s = 0;
            s_active_retransmit_ms = 0;
            clear_mqtt_inflight();
        }
        return;
    }

    /* Giu nguyen session neu da chay cung keep_alive va retransmit_timeout */
    if (s_mqtt_client && s_active_keep_alive_s == ka && s_active_retransmit_ms == rto) {
        return;
    }

    if (s_mqtt_client) {
        ESP_LOGI(TAG, "MQTT_RECONFIG keep_alive=%d->%d rto=%d->%d",
                 s_active_keep_alive_s, ka, s_active_retransmit_ms, rto);
        esp_mqtt_client_stop(s_mqtt_client);
        esp_mqtt_client_destroy(s_mqtt_client);
        s_mqtt_client = NULL;
        s_mqtt_connected = false;
        clear_mqtt_inflight();
    }

    char lwt_topic[64];
    snprintf(lwt_topic, sizeof(lwt_topic), "ee4266/%s/%s/status", GROUP_ID, DEV_ID);

    esp_mqtt_client_config_t mqtt_cfg = {
        .broker = {
            .address = {
                .uri = MQTT_BROKER_URI,
            },
        },
        .credentials = {
            .client_id = MQTT_CLIENT_ID,
        },
        .session = {
            .keepalive = ka,
            .disable_clean_session = true, /* Clean Session = 0 */
            .message_retransmit_timeout = rto,
            .last_will = {
                .topic = lwt_topic,
                .msg = "offline",
                .msg_len = 7,
                .qos = 1,
                .retain = 1,
            },
        },
        .network = {
            .reconnect_timeout_ms = 2000,
        },
        .outbox = {
            .limit = 0,
        },
    };

    s_mqtt_client = esp_mqtt_client_init(&mqtt_cfg);
    if (!s_mqtt_client) {
        ESP_LOGE(TAG, "MQTT_INIT_FAIL");
        return;
    }
    esp_mqtt_client_register_event(s_mqtt_client, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL);
    esp_err_t err = esp_mqtt_client_start(s_mqtt_client);
    if (err == ESP_OK) {
        s_active_keep_alive_s = ka;
        s_active_retransmit_ms = rto;
        ESP_LOGI(TAG, "MQTT_STARTED client_id=%s keep_alive=%d rto_ms=%d outbox_expiry_ms=%d",
                 MQTT_CLIENT_ID, ka, rto, CONFIG_MQTT_OUTBOX_EXPIRED_TIMEOUT_MS);
    } else {
        ESP_LOGE(TAG, "MQTT_START_ERR err=%d", (int)err);
        esp_mqtt_client_destroy(s_mqtt_client);
        s_mqtt_client = NULL;
    }
}

static void record_mqtt_inflight(int msg_id, const sample_msg_t *msg, int64_t t_send_start) {
    bool already_done = false;
    xSemaphoreTake(s_inflight_mux, portMAX_DELAY);
    for (int i = 0; i < s_early_done_count; i++) {
        if (s_early_done_ids[i] == msg_id) {
            already_done = true;
            s_early_done_ids[i] = s_early_done_ids[--s_early_done_count];
            break;
        }
    }
    if (!already_done) {
        int slot = -1;
        for (int i = 0; i < MQTT_INFLIGHT_LEN; i++) {
            if (!s_mqtt_inflight[i].used) {
                slot = i;
                break;
            }
        }
        if (slot < 0) slot = 0;
        s_mqtt_inflight[slot].used = true;
        s_mqtt_inflight[slot].msg_id = msg_id;
        s_mqtt_inflight[slot].seq = msg->seq;
        s_mqtt_inflight[slot].ts_gen_ms = msg->ts_gen_ms;
        s_mqtt_inflight[slot].t_send_start = t_send_start;
        s_mqtt_inflight[slot].is_warmup = msg->is_warmup;
    }
    xSemaphoreGive(s_inflight_mux);

    if (already_done && !msg->is_warmup) {
        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        cnt_send_ok++;
        xSemaphoreGive(s_state_mux);
        ESP_LOGI(TAG, "MQTT_DONE_FAST seq=%" PRIu32 " msg_id=%d t_start=%" PRId64 " t_done=%" PRId64,
                 msg->seq, msg_id, t_send_start, get_time_ms());
    }
}

/* ==================== CoAP Callbacks (F1, F2, F4, F6) ==================== */

static coap_response_t response_handler(coap_session_t *session,
                                        const coap_pdu_t *sent,
                                        const coap_pdu_t *received,
                                        const coap_mid_t mid) {
    (void)session;
    (void)sent;
    if (!s_awaiting_resp || !received) {
        return COAP_RESPONSE_OK;
    }

    coap_pdu_code_t code = coap_pdu_get_code(received);
    if (code == COAP_EMPTY_CODE) {
        if (mid == s_cur_mid) {
            s_got_ack_only = true;
            ESP_LOGI(TAG, "CON_EMPTY_ACK seq=%" PRIu32 " mid=%d t_ms=%" PRId64,
                     s_cur_seq, (int)mid, get_time_ms());
        }
        return COAP_RESPONSE_OK;
    }

    coap_bin_const_t tok = coap_pdu_get_token(received);
    if (tok.length != s_cur_token_len || memcmp(tok.s, s_cur_token, s_cur_token_len) != 0) {
        return COAP_RESPONSE_OK;
    }

    if (code == COAP_RESPONSE_CODE_CHANGED) {
        s_got_204 = true;
    } else {
        s_got_nack = true;
        s_last_resp_code = (int)code;
        ESP_LOGW(TAG, "COAP_UNEXPECTED_CODE seq=%" PRIu32 " code=%d", s_cur_seq, (int)code);
    }
    return COAP_RESPONSE_OK;
}

static void coap_nack_handler(coap_session_t *session,
                              const coap_pdu_t *sent,
                              const coap_nack_reason_t reason,
                              const coap_mid_t mid) {
    (void)session;
    if (!s_awaiting_resp) {
        return;
    }
    bool match = (mid == s_cur_mid);
    if (!match && sent != NULL) {
        coap_bin_const_t tok = coap_pdu_get_token(sent);
        match = (tok.length == s_cur_token_len) &&
                (memcmp(tok.s, s_cur_token, s_cur_token_len) == 0);
    }
    if (match) {
        s_got_nack = true;
        s_last_nack_reason = (int)reason;
        ESP_LOGW(TAG, "CON_NACK seq=%" PRIu32 " mid=%d reason=%d t_ms=%" PRId64,
                 s_cur_seq, (int)mid, (int)reason, get_time_ms());
    }
}

/* GET /time (F1 & Muc 6.7) */
static void hnd_get_time(coap_resource_t *resource, coap_session_t *session,
                         const coap_pdu_t *request, const coap_string_t *query,
                         coap_pdu_t *response) {
    (void)resource; (void)session; (void)request; (void)query;
    char buf[64];
    int len = snprintf(buf, sizeof(buf), "{\"t_esp\":%" PRId64 "}", get_time_ms());
    coap_pdu_set_code(response, COAP_RESPONSE_CODE_CONTENT);
    coap_add_data(response, (size_t)len, (const uint8_t *)buf);
}

/* GET /stats (F2) */
static void hnd_get_stats(coap_resource_t *resource, coap_session_t *session,
                          const coap_pdu_t *request, const coap_string_t *query,
                          coap_pdu_t *response) {
    (void)resource; (void)session; (void)request; (void)query;
    char run_copy[RUN_ID_MAX_LEN];
    node_mode_t mode_copy;
    run_phase_t phase_copy;
    uint32_t gen, enq, drop, ok, fail;
    unsigned long max_q, cur_q;
    int ka, rto, led;
    int inflight = 0;
    int64_t last_ver;

    xSemaphoreTake(s_state_mux, portMAX_DELAY);
    strncpy(run_copy, s_run_id, sizeof(run_copy) - 1);
    run_copy[sizeof(run_copy) - 1] = '\0';
    mode_copy = s_mode;
    phase_copy = s_phase;
    gen = cnt_generated;
    enq = cnt_enqueued;
    drop = cnt_dropped_src;
    ok = cnt_send_ok;
    fail = cnt_send_fail;
    max_q = (unsigned long)max_q_len;
    ka = s_active_keep_alive_s ? s_active_keep_alive_s : s_target_keep_alive_s;
    rto = s_active_retransmit_ms ? s_active_retransmit_ms : s_target_retransmit_ms;
    led = s_led_state;
    last_ver = s_last_ver;
    xSemaphoreGive(s_state_mux);

    xSemaphoreTake(s_inflight_mux, portMAX_DELAY);
    for (int i = 0; i < MQTT_INFLIGHT_LEN; i++) {
        if (s_mqtt_inflight[i].used) {
            inflight++;
        }
    }
    xSemaphoreGive(s_inflight_mux);

    cur_q = (unsigned long)uxQueueMessagesWaiting(s_sample_queue);

    char buf[600];
    int len = snprintf(
        buf, sizeof(buf),
        "{\"run\":\"%s\",\"dev\":\"%s\",\"boot\":%" PRId32
        ",\"mode\":\"%s\",\"phase\":\"%s\""
        ",\"generated\":%" PRIu32 ",\"enqueued\":%" PRIu32
        ",\"dropped_src\":%" PRIu32 ",\"send_ok\":%" PRIu32
        ",\"send_fail\":%" PRIu32 ",\"max_q_len\":%lu,\"q_len\":%lu"
        ",\"mqtt_connected\":%s,\"mqtt_inflight\":%d,\"sntp_sync_count\":%" PRIu32
        ",\"last_sntp_ms\":%" PRId64 ",\"led_state\":%d,\"last_ver\":%" PRId64
        ",\"keep_alive_s\":%d,\"outbox_expiry_ms\":%d,\"retransmit_timeout_ms\":%d"
        ",\"coap_ack_timeout_s\":%d,\"coap_max_retransmit\":%d,\"coap_nstart\":%d}",
        run_copy, DEV_ID, s_boot_count,
        mode_to_str(mode_copy), phase_to_str(phase_copy),
        gen, enq, drop, ok, fail, max_q, cur_q,
        s_mqtt_connected ? "true" : "false", inflight,
        s_sntp_sync_count, s_last_sntp_ms,
        led, last_ver, ka, CONFIG_MQTT_OUTBOX_EXPIRED_TIMEOUT_MS, rto,
        COAP_ACK_TIMEOUT_SEC, COAP_MAX_RETRANSMIT_VAL, COAP_NSTART_VAL);

    if (len < 0) len = 0;
    if ((size_t)len >= sizeof(buf)) len = (int)sizeof(buf) - 1;

    log_stats_line("STATS_QUERY");
    coap_pdu_set_code(response, COAP_RESPONSE_CODE_CONTENT);
    coap_add_data(response, (size_t)len, (const uint8_t *)buf);
}

/* POST /control (dieu khien run_id, mode, warmup, count, stop, reset_cmd, mqtt_start/stop) */
static void hnd_post_control(coap_resource_t *resource, coap_session_t *session,
                             const coap_pdu_t *request, const coap_string_t *query,
                             coap_pdu_t *response) {
    (void)resource; (void)session; (void)query;
    size_t data_len = 0;
    const uint8_t *data = NULL;
    coap_get_data(request, &data_len, &data);

    char *raw = (data && data_len > 0) ? strndup((const char *)data, data_len) : NULL;
    cJSON *root = raw ? cJSON_Parse(raw) : NULL;
    free(raw);

    if (!root) {
        const char *err = "{\"ok\":false,\"err\":\"bad_json\"}";
        coap_pdu_set_code(response, COAP_RESPONSE_CODE_BAD_REQUEST);
        coap_add_data(response, strlen(err), (const uint8_t *)err);
        return;
    }

    const cJSON *j_action = cJSON_GetObjectItem(root, "action");
    const char *action = cJSON_IsString(j_action) ? j_action->valuestring : "";

    char resp_buf[192];
    bool ok = true;

    if (strcmp(action, "start") == 0) {
        const cJSON *j_run = cJSON_GetObjectItem(root, "run");
        const cJSON *j_mode = cJSON_GetObjectItem(root, "mode");
        const cJSON *j_count = cJSON_GetObjectItem(root, "count");
        const cJSON *j_interval = cJSON_GetObjectItem(root, "interval_ms");
        const cJSON *j_warmup = cJSON_GetObjectItem(root, "warmup_s");
        const cJSON *j_ka = cJSON_GetObjectItem(root, "keep_alive_s");
        const cJSON *j_rto = cJSON_GetObjectItem(root, "retransmit_timeout_ms");

        node_mode_t new_mode = MODE_A_CON;
        if (cJSON_IsString(j_mode) && !str_to_mode(j_mode->valuestring, &new_mode)) {
            ok = false;
            snprintf(resp_buf, sizeof(resp_buf), "{\"ok\":false,\"err\":\"bad_mode\"}");
        } else {
            uint32_t count = cJSON_IsNumber(j_count) ? (uint32_t)j_count->valuedouble : 200;
            uint32_t interval_ms = cJSON_IsNumber(j_interval) ? (uint32_t)j_interval->valuedouble : 1000;
            if (interval_ms < 50) interval_ms = 50;
            uint32_t warmup_s = cJSON_IsNumber(j_warmup) ? (uint32_t)j_warmup->valuedouble : 10;
            int ka = cJSON_IsNumber(j_ka) ? j_ka->valueint : DEFAULT_KEEPALIVE_S;
            if (ka < 5) ka = 5;
            int rto = cJSON_IsNumber(j_rto) ? j_rto->valueint : DEFAULT_RETRANSMIT_MS;
            if (rto < 1000) rto = 1000;

            drain_sample_queue();
            clear_mqtt_inflight();

            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            if (cJSON_IsString(j_run) && strlen(j_run->valuestring) > 0) {
                strncpy(s_run_id, j_run->valuestring, sizeof(s_run_id) - 1);
                s_run_id[sizeof(s_run_id) - 1] = '\0';
            }
            s_mode = new_mode;
            s_target_samples = count;
            s_interval_ms = interval_ms;
            s_warmup_target = (warmup_s > 0 && new_mode != MODE_C && new_mode != MODE_IDLE)
                              ? ((warmup_s * 1000U) / interval_ms) : 0;
            if (warmup_s > 0 && new_mode != MODE_C && new_mode != MODE_IDLE && s_warmup_target == 0) {
                s_warmup_target = 1;
            }
            reset_counters_locked();
            s_timer_reset_req = true;
            s_abort_current = true;
            s_target_keep_alive_s = ka;
            s_target_retransmit_ms = rto;
            s_target_mqtt_enabled = is_mqtt_mode(new_mode);
            s_mqtt_cmd_pending = true;
            if (new_mode == MODE_C || new_mode == MODE_IDLE) {
                s_phase = PHASE_IDLE;
            } else {
                s_phase = (s_warmup_target > 0) ? PHASE_WARMUP : PHASE_RUN;
            }
            run_phase_t ph = s_phase;
            xSemaphoreGive(s_state_mux);

            ESP_LOGI(TAG, "CTRL_START run=%s mode=%s phase=%s count=%" PRIu32 " interval_ms=%" PRIu32 " warmup_n=%" PRIu32,
                     s_run_id, mode_to_str(new_mode), phase_to_str(ph), count, interval_ms, s_warmup_target);
            snprintf(resp_buf, sizeof(resp_buf),
                     "{\"ok\":true,\"run\":\"%s\",\"mode\":\"%s\",\"phase\":\"%s\",\"boot\":%" PRId32 "}",
                     s_run_id, mode_to_str(new_mode), phase_to_str(ph), s_boot_count);
        }
    } else if (strcmp(action, "stop") == 0) {
        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        s_phase = PHASE_IDLE;
        s_abort_current = true;
        xSemaphoreGive(s_state_mux);
        log_stats_line("CTRL_STOP");
        snprintf(resp_buf, sizeof(resp_buf), "{\"ok\":true,\"phase\":\"idle\"}");
    } else if (strcmp(action, "reset_cmd") == 0) {
        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        s_last_ver = -1;
        s_cmd_hist_count = 0;
        s_cmd_hist_next = 0;
        memset(s_cmd_hist, 0, sizeof(s_cmd_hist));
        s_led_state = 0;
        gpio_set_level(LED_GPIO_PIN, 0);
        xSemaphoreGive(s_state_mux);
        ESP_LOGI(TAG, "CTRL_RESET_CMD led=0 last_ver=-1");
        snprintf(resp_buf, sizeof(resp_buf), "{\"ok\":true,\"led\":0,\"last_ver\":-1}");
    } else if (strcmp(action, "mqtt_start") == 0) {
        const cJSON *j_ka = cJSON_GetObjectItem(root, "keep_alive_s");
        const cJSON *j_rto = cJSON_GetObjectItem(root, "retransmit_timeout_ms");
        int ka = cJSON_IsNumber(j_ka) ? j_ka->valueint : DEFAULT_KEEPALIVE_S;
        int rto = cJSON_IsNumber(j_rto) ? j_rto->valueint : DEFAULT_RETRANSMIT_MS;
        if (ka < 5) ka = 5;
        if (rto < 1000) rto = 1000;
        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        s_target_keep_alive_s = ka;
        s_target_retransmit_ms = rto;
        s_target_mqtt_enabled = true;
        s_mqtt_cmd_pending = true;
        xSemaphoreGive(s_state_mux);
        snprintf(resp_buf, sizeof(resp_buf), "{\"ok\":true,\"mqtt\":\"starting\",\"keep_alive_s\":%d}", ka);
    } else if (strcmp(action, "mqtt_stop") == 0) {
        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        s_target_mqtt_enabled = false;
        s_mqtt_cmd_pending = true;
        xSemaphoreGive(s_state_mux);
        snprintf(resp_buf, sizeof(resp_buf), "{\"ok\":true,\"mqtt\":\"stopping\"}");
    } else if (strcmp(action, "sntp_sync") == 0) {
        uint32_t before = s_sntp_sync_count;
        bool restarted = esp_sntp_restart();
        ESP_LOGI(TAG, "CTRL_SNTP_SYNC restarted=%d count_before=%" PRIu32 " t_ms=%" PRId64,
                 (int)restarted, before, get_time_ms());
        snprintf(resp_buf, sizeof(resp_buf),
                 "{\"ok\":true,\"restarted\":%s,\"sntp_sync_count\":%" PRIu32 "}",
                 restarted ? "true" : "false", before);
    } else {
        ok = false;
        snprintf(resp_buf, sizeof(resp_buf), "{\"ok\":false,\"err\":\"unknown_action\"}");
    }

    cJSON_Delete(root);
    coap_pdu_set_code(response, ok ? COAP_RESPONSE_CODE_CHANGED : COAP_RESPONSE_CODE_BAD_REQUEST);
    coap_add_data(response, strlen(resp_buf), (const uint8_t *)resp_buf);
}

/* PUT /actuator/led (F6 & Muc 5.3) */
static void hnd_put_led(coap_resource_t *resource, coap_session_t *session,
                        const coap_pdu_t *request, const coap_string_t *query,
                        coap_pdu_t *response) {
    (void)resource; (void)session; (void)query;
    size_t data_len = 0;
    const uint8_t *data = NULL;
    coap_get_data(request, &data_len, &data);

    char *raw = (data && data_len > 0) ? strndup((const char *)data, data_len) : NULL;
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

    char resp_buf[192];

    /* 1. Kiem tra trung trong 32 cmd_id gan nhat -> tra status="duplicate", KHONG thuc thi lai */
    xSemaphoreTake(s_state_mux, portMAX_DELAY);
    for (int i = 0; i < s_cmd_hist_count; i++) {
        if (cmd_id[0] != '\0' && strcmp(s_cmd_hist[i].cmd_id, cmd_id) == 0) {
            snprintf(resp_buf, sizeof(resp_buf),
                     "{\"cmd_id\":\"%s\",\"ver\":%" PRId64 ",\"led\":%d,\"status\":\"duplicate\",\"t_applied\":%" PRId64 "}",
                     s_cmd_hist[i].cmd_id, s_cmd_hist[i].ver, s_cmd_hist[i].led, s_cmd_hist[i].t_applied);
            xSemaphoreGive(s_state_mux);
            ESP_LOGI(TAG, "CMD led -> %s", resp_buf);
            coap_pdu_set_code(response, COAP_RESPONSE_CODE_CHANGED);
            coap_add_data(response, strlen(resp_buf), (const uint8_t *)resp_buf);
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
        /* Thuc thi dat trang thai LED (0/1, khong toggle) truoc khi tra 2.04 */
        s_led_state = (led_req != 0) ? 1 : 0;
        gpio_set_level(LED_GPIO_PIN, s_led_state);
        s_last_ver = ver;
    }

    int led_out = s_led_state;
    snprintf(resp_buf, sizeof(resp_buf),
             "{\"cmd_id\":\"%s\",\"ver\":%" PRId64 ",\"led\":%d,\"status\":\"%s\",\"t_applied\":%" PRId64 "}",
             cmd_id, ver, led_out, status, t_now);

    /* Luu vao ring buffer 32 cmd_id */
    strncpy(s_cmd_hist[s_cmd_hist_next].cmd_id, cmd_id, sizeof(s_cmd_hist[0].cmd_id) - 1);
    s_cmd_hist[s_cmd_hist_next].cmd_id[sizeof(s_cmd_hist[0].cmd_id) - 1] = '\0';
    s_cmd_hist[s_cmd_hist_next].ver = ver;
    s_cmd_hist[s_cmd_hist_next].led = led_out;
    s_cmd_hist[s_cmd_hist_next].t_applied = t_now;
    s_cmd_hist_next = (s_cmd_hist_next + 1) % CMD_HISTORY_LEN;
    if (s_cmd_hist_count < CMD_HISTORY_LEN) s_cmd_hist_count++;
    xSemaphoreGive(s_state_mux);

    ESP_LOGI(TAG, "CMD led -> %s", resp_buf);
    coap_pdu_set_code(response, COAP_RESPONSE_CODE_CHANGED);
    coap_add_data(response, strlen(resp_buf), (const uint8_t *)resp_buf);
    cJSON_Delete(root);
}

/* ==================== Task sinh mau (F2) ==================== */

static void sensor_gen_task(void *pvParameters) {
    (void)pvParameters;
    TickType_t xLastWakeTime = xTaskGetTickCount();

    while (1) {
        uint32_t interval_ms = 1000;
        run_phase_t ph;
        bool reset_timer;

        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        interval_ms = s_interval_ms;
        ph = s_phase;
        reset_timer = s_timer_reset_req;
        s_timer_reset_req = false;
        xSemaphoreGive(s_state_mux);

        if (reset_timer || ph == PHASE_IDLE) {
            xLastWakeTime = xTaskGetTickCount();
            if (ph == PHASE_IDLE) {
                vTaskDelay(pdMS_TO_TICKS(50));
                continue;
            }
        }

        vTaskDelayUntil(&xLastWakeTime, pdMS_TO_TICKS(interval_ms));

        sample_msg_t msg = { 0 };
        bool should_send = false;
        bool just_finished = false;
        bool dropped = false;
        uint32_t gen_snap = 0, enq_snap = 0, drop_snap = 0;

        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        if (s_phase == PHASE_WARMUP) {
            s_warmup_seq++;
            snprintf(msg.run, sizeof(msg.run), "%.39s-warmup", s_run_id);
            msg.boot = s_boot_count;
            msg.seq = s_warmup_seq;
            msg.ts_gen_ms = get_time_ms();
            msg.value = 27.0f + (s_warmup_seq % 10) * 0.1f;
            msg.mode = s_mode;
            msg.is_warmup = true;
            should_send = true;

            if (s_warmup_seq >= s_warmup_target) {
                s_phase = PHASE_RUN;
                s_gen_seq = 0;
                ESP_LOGI(TAG, "PHASE_RUN_START run=%s mode=%s t_ms=%" PRId64,
                         s_run_id, mode_to_str(s_mode), get_time_ms());
            }
        } else if (s_phase == PHASE_RUN) {
            s_gen_seq++;
            cnt_generated++;
            strncpy(msg.run, s_run_id, sizeof(msg.run) - 1);
            msg.run[sizeof(msg.run) - 1] = '\0';
            msg.boot = s_boot_count;
            msg.seq = s_gen_seq;
            msg.ts_gen_ms = get_time_ms();
            msg.value = 27.0f + (s_gen_seq % 10) * 0.1f;
            msg.mode = s_mode;
            msg.is_warmup = false;
            should_send = true;

            if (s_target_samples > 0 && s_gen_seq >= s_target_samples) {
                s_phase = PHASE_IDLE;
                s_gen_finished = true;
                just_finished = true;
            }
        }
        xSemaphoreGive(s_state_mux);

        if (should_send) {
            if (xQueueSend(s_sample_queue, &msg, 0) == pdTRUE) {
                if (!msg.is_warmup) {
                    UBaseType_t q_len = uxQueueMessagesWaiting(s_sample_queue);
                    xSemaphoreTake(s_state_mux, portMAX_DELAY);
                    cnt_enqueued++;
                    if (q_len > max_q_len) max_q_len = q_len;
                    xSemaphoreGive(s_state_mux);
                }
            } else if (!msg.is_warmup) {
                dropped = true;
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_dropped_src++;
                xSemaphoreGive(s_state_mux);
            }
        }

        if (dropped) {
            ESP_LOGW(TAG, "DROP_SRC seq=%" PRIu32 " queue_full", msg.seq);
        }
        if (just_finished) {
            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            gen_snap = cnt_generated;
            enq_snap = cnt_enqueued;
            drop_snap = cnt_dropped_src;
            xSemaphoreGive(s_state_mux);
            ESP_LOGI(TAG, "GEN_DONE run=%s generated=%" PRIu32 " enqueued=%" PRIu32 " dropped_src=%" PRIu32 " t_ms=%" PRId64,
                     msg.run, gen_snap, enq_snap, drop_snap, get_time_ms());
        }
    }
}

/* ==================== CoAP Worker + MQTT Sender (F4, F3, F6) ==================== */

static bool ensure_coap_session(coap_context_t *ctx, const coap_address_t *dst_addr) {
    if (s_coap_session != NULL) {
        return true;
    }
    s_coap_session = coap_new_client_session(ctx, NULL, dst_addr, COAP_PROTO_UDP);
    if (!s_coap_session) {
        ESP_LOGE(TAG, "coap_new_client_session failed");
        return false;
    }
    coap_fixed_point_t ack_to = { COAP_ACK_TIMEOUT_SEC, 0 };
    coap_session_set_ack_timeout(s_coap_session, ack_to);
    coap_session_set_max_retransmit(s_coap_session, COAP_MAX_RETRANSMIT_VAL);
    ESP_LOGI(TAG, "COAP_SESSION_INIT ack_timeout=%d s max_retransmit=%d nstart=%d",
             COAP_ACK_TIMEOUT_SEC, COAP_MAX_RETRANSMIT_VAL, COAP_NSTART_VAL);
    return true;
}

static void send_sample_coap(coap_context_t *ctx, const coap_address_t *dst_addr,
                             const sample_msg_t *msg, const char *payload) {
    if (!ensure_coap_session(ctx, dst_addr)) {
        if (!msg->is_warmup) {
            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            cnt_send_fail++;
            xSemaphoreGive(s_state_mux);
        }
        return;
    }

    bool use_con = (msg->mode == MODE_A_CON);
    coap_pdu_t *pdu = coap_new_pdu(use_con ? COAP_MESSAGE_CON : COAP_MESSAGE_NON,
                                   COAP_REQUEST_CODE_POST, s_coap_session);
    if (!pdu) {
        if (!msg->is_warmup) {
            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            cnt_send_fail++;
            xSemaphoreGive(s_state_mux);
        }
        return;
    }

    uint8_t token[4];
    size_t token_len = sizeof(token);
    coap_session_new_token(s_coap_session, &token_len, token);
    coap_add_token(pdu, token_len, token);

    coap_mid_t planned_mid = coap_new_message_id(s_coap_session);
    coap_pdu_set_mid(pdu, planned_mid);

    coap_optlist_t *optlist = NULL;
    coap_insert_optlist(&optlist,
                        coap_new_optlist(COAP_OPTION_URI_PATH, 9, (const uint8_t *)"telemetry"));
    coap_add_optlist_pdu(pdu, &optlist);
    coap_delete_optlist(optlist);
    coap_add_data(pdu, strlen(payload), (const uint8_t *)payload);

    s_got_204 = false;
    s_got_ack_only = false;
    s_got_nack = false;
    s_last_nack_reason = 0;
    s_last_resp_code = 0;
    s_cur_seq = msg->seq;
    s_cur_mid = planned_mid;
    s_cur_token_len = token_len;
    memcpy(s_cur_token, token, token_len);
    s_awaiting_resp = use_con;
    s_abort_current = false;

    int64_t t_send_start = get_time_ms();
    coap_mid_t sent_mid = coap_send(s_coap_session, pdu);

    if (use_con) {
        if (sent_mid == COAP_INVALID_MID) {
            s_awaiting_resp = false;
            if (!msg->is_warmup) {
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_send_fail++;
                xSemaphoreGive(s_state_mux);
            }
            ESP_LOGW(TAG, "CON_SEND_ERR seq=%" PRIu32 " mid=%d", msg->seq, (int)planned_mid);
            return;
        }
        s_cur_mid = sent_mid;

        while (!s_got_204 && !s_got_nack &&
               (get_time_ms() - t_send_start) < COAP_SAFETY_TIMEOUT_MS) {
            coap_io_process(ctx, 50);
            if (s_abort_current) break;
        }
        int64_t t_done = get_time_ms();
        s_awaiting_resp = false;

        if (s_got_204) {
            if (!msg->is_warmup) {
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_send_ok++;
                uint32_t ok = cnt_send_ok, fail = cnt_send_fail;
                xSemaphoreGive(s_state_mux);
                ESP_LOGI(TAG,
                         "CON seq=%" PRIu32 " | mid=%d | t_gen=%" PRId64
                         " | t_start=%" PRId64 " | t_done=%" PRId64
                         " (2.04) | ack_only=%d | ok=%" PRIu32 " fail=%" PRIu32,
                         msg->seq, (int)sent_mid, msg->ts_gen_ms, t_send_start, t_done,
                         (int)s_got_ack_only, ok, fail);
            } else {
                ESP_LOGI(TAG, "CON_WARMUP seq=%" PRIu32 " | t_done=%" PRId64 " (2.04)",
                         msg->seq, t_done);
            }
        } else if (s_abort_current) {
            ESP_LOGI(TAG, "CON seq=%" PRIu32 " ABORTED by control command", msg->seq);
        } else {
            if (!msg->is_warmup) {
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_send_fail++;
                uint32_t ok = cnt_send_ok, fail = cnt_send_fail;
                xSemaphoreGive(s_state_mux);
                ESP_LOGW(TAG,
                         "CON seq=%" PRIu32 " FAIL | mid=%d | t_gen=%" PRId64
                         " | t_start=%" PRId64 " | t_done=%" PRId64
                         " | nack=%d reason=%d code=%d | ok=%" PRIu32 " fail=%" PRIu32,
                         msg->seq, (int)sent_mid, msg->ts_gen_ms, t_send_start, t_done,
                         (int)s_got_nack, s_last_nack_reason, s_last_resp_code, ok, fail);
            } else {
                ESP_LOGW(TAG, "CON_WARMUP seq=%" PRIu32 " FAIL", msg->seq);
            }
        }
    } else {
        /* A-NON: gui 1 lan, khong truyen lai */
        if (sent_mid == COAP_INVALID_MID) {
            if (!msg->is_warmup) {
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_send_fail++;
                uint32_t ok = cnt_send_ok, fail = cnt_send_fail;
                xSemaphoreGive(s_state_mux);
                ESP_LOGW(TAG, "NON seq=%" PRIu32 " FAIL | t_gen=%" PRId64
                         " | t_start=%" PRId64 " | ok=%" PRIu32 " fail=%" PRIu32,
                         msg->seq, msg->ts_gen_ms, t_send_start, ok, fail);
            }
        } else {
            coap_io_process(ctx, 10);
            if (!msg->is_warmup) {
                xSemaphoreTake(s_state_mux, portMAX_DELAY);
                cnt_send_ok++;
                uint32_t ok = cnt_send_ok, fail = cnt_send_fail;
                xSemaphoreGive(s_state_mux);
                ESP_LOGI(TAG, "NON seq=%" PRIu32 " | mid=%d | t_gen=%" PRId64
                         " | t_start=%" PRId64 " | ok=%" PRIu32 " fail=%" PRIu32,
                         msg->seq, (int)sent_mid, msg->ts_gen_ms, t_send_start, ok, fail);
            } else {
                ESP_LOGI(TAG, "NON_WARMUP seq=%" PRIu32 " | mid=%d", msg->seq, (int)sent_mid);
            }
        }
    }
}

static void send_sample_mqtt(const sample_msg_t *msg, const char *payload) {
    if (!s_mqtt_client) {
        if (!msg->is_warmup) {
            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            cnt_send_fail++;
            xSemaphoreGive(s_state_mux);
        }
        ESP_LOGW(TAG, "MQTT_NOT_READY seq=%" PRIu32, msg->seq);
        return;
    }

    int qos = 1;
    if (msg->mode == MODE_B_Q0) qos = 0;
    else if (msg->mode == MODE_B_Q2) qos = 2;

    char topic[64];
    snprintf(topic, sizeof(topic), "ee4266/%s/%s/sensor/temp", GROUP_ID, DEV_ID);

    int64_t t_send_start = get_time_ms();
    int msg_id = esp_mqtt_client_publish(s_mqtt_client, topic, payload, 0, qos, 0);

    if (msg_id < 0) {
        if (!msg->is_warmup) {
            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            cnt_send_fail++;
            xSemaphoreGive(s_state_mux);
        }
        ESP_LOGW(TAG, "MQTT_PUB_FAIL seq=%" PRIu32 " qos=%d t_gen=%" PRId64 " t_start=%" PRId64,
                 msg->seq, qos, msg->ts_gen_ms, t_send_start);
        return;
    }

    if (qos == 0) {
        int64_t t_done = get_time_ms();
        if (!msg->is_warmup) {
            xSemaphoreTake(s_state_mux, portMAX_DELAY);
            cnt_send_ok++;
            uint32_t ok = cnt_send_ok, fail = cnt_send_fail;
            xSemaphoreGive(s_state_mux);
            ESP_LOGI(TAG,
                     "MQTT_DONE seq=%" PRIu32 " qos=0 | t_gen=%" PRId64
                     " | t_start=%" PRId64 " | t_done=%" PRId64
                     " | ok=%" PRIu32 " fail=%" PRIu32,
                     msg->seq, msg->ts_gen_ms, t_send_start, t_done, ok, fail);
        } else {
            ESP_LOGI(TAG, "MQTT_WARMUP_DONE seq=%" PRIu32 " qos=0", msg->seq);
        }
    } else {
        record_mqtt_inflight(msg_id, msg, t_send_start);
        if (!msg->is_warmup) {
            ESP_LOGI(TAG,
                     "MQTT_SENT seq=%" PRIu32 " qos=%d msg_id=%d | t_gen=%" PRId64 " | t_start=%" PRId64,
                     msg->seq, qos, msg_id, msg->ts_gen_ms, t_send_start);
        }
    }
}

static void worker_task(void *pvParameters) {
    (void)pvParameters;
    coap_startup();

    coap_address_t listen_addr;
    coap_address_init(&listen_addr);
    listen_addr.addr.sin.sin_family = AF_INET;
    listen_addr.addr.sin.sin_port = htons(COAP_DEFAULT_PORT);
    listen_addr.addr.sin.sin_addr.s_addr = htonl(INADDR_ANY);

    coap_context_t *ctx = coap_new_context(&listen_addr);
    if (!ctx) {
        ESP_LOGE(TAG, "coap_new_context failed");
        vTaskDelete(NULL);
        return;
    }
    coap_register_response_handler(ctx, response_handler);
    coap_register_nack_handler(ctx, coap_nack_handler);

    coap_resource_t *r_time = coap_resource_init(coap_make_str_const("time"), 0);
    coap_register_handler(r_time, COAP_REQUEST_GET, hnd_get_time);
    coap_add_resource(ctx, r_time);

    coap_resource_t *r_stats = coap_resource_init(coap_make_str_const("stats"), 0);
    coap_register_handler(r_stats, COAP_REQUEST_GET, hnd_get_stats);
    coap_add_resource(ctx, r_stats);

    coap_resource_t *r_ctrl = coap_resource_init(coap_make_str_const("control"), 0);
    coap_register_handler(r_ctrl, COAP_REQUEST_POST, hnd_post_control);
    coap_add_resource(ctx, r_ctrl);

    coap_resource_t *r_led = coap_resource_init(coap_make_str_const("actuator/led"), 0);
    coap_register_handler(r_led, COAP_REQUEST_PUT, hnd_put_led);
    coap_add_resource(ctx, r_led);

    coap_address_t dst_addr;
    coap_address_init(&dst_addr);
    struct addrinfo hints = { .ai_family = AF_INET, .ai_socktype = SOCK_DGRAM };
    struct addrinfo *res = NULL;
    if (getaddrinfo(COAP_GW_HOST, COAP_GW_PORT, &hints, &res) == 0 && res != NULL) {
        memcpy(&dst_addr.addr.sin, res->ai_addr, sizeof(struct sockaddr_in));
        dst_addr.size = sizeof(struct sockaddr_in);
        freeaddrinfo(res);
    } else {
        ESP_LOGE(TAG, "getaddrinfo(%s:%s) failed", COAP_GW_HOST, COAP_GW_PORT);
    }

    ESP_LOGI(TAG, "COAP_SERVER_READY port=5683 resources=[/time,/stats,/control,/actuator/led]");

    sample_msg_t msg;
    char payload[200];

    while (1) {
        coap_io_process(ctx, 50);
        mqtt_apply_pending();

        if (xQueueReceive(s_sample_queue, &msg, 0) == pdTRUE) {
            snprintf(payload, sizeof(payload),
                     "{\"run\":\"%s\",\"dev\":\"%s\",\"boot\":%" PRId32
                     ",\"seq\":%" PRIu32 ",\"ts\":%" PRId64 ",\"v\":%.1f}",
                     msg.run, DEV_ID, msg.boot, msg.seq, msg.ts_gen_ms, msg.value);

            if (msg.mode == MODE_A_CON || msg.mode == MODE_A_NON) {
                send_sample_coap(ctx, &dst_addr, &msg, payload);
            } else if (is_mqtt_mode(msg.mode)) {
                send_sample_mqtt(&msg, payload);
            }
        }

        bool print_summary = false;
        xSemaphoreTake(s_state_mux, portMAX_DELAY);
        if (s_gen_finished && uxQueueMessagesWaiting(s_sample_queue) == 0) {
            s_gen_finished = false;
            print_summary = true;
        }
        xSemaphoreGive(s_state_mux);

        if (print_summary) {
            log_stats_line("RUN_SEND_QUEUE_EMPTY");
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

    s_state_mux = xSemaphoreCreateMutex();
    s_inflight_mux = xSemaphoreCreateMutex();
    s_sample_queue = xQueueCreate(SAMPLE_QUEUE_LEN, sizeof(sample_msg_t));

    gpio_reset_pin(LED_GPIO_PIN);
    gpio_set_direction(LED_GPIO_PIN, GPIO_MODE_OUTPUT);
    gpio_set_level(LED_GPIO_PIN, 0);

    s_boot_count = update_boot_counter();
    ESP_LOGI(TAG, "BOOT dev=%s boot=%" PRId32 " led_gpio=%d queue_len=%d",
             DEV_ID, s_boot_count, LED_GPIO_PIN, SAMPLE_QUEUE_LEN);

    wifi_init_sta();
    sync_sntp_once();

    xTaskCreate(sensor_gen_task, "sensor_gen", 4096, NULL, 5, NULL);
    xTaskCreate(worker_task, "net_worker", 10240, NULL, 5, NULL);
}
