idf_component_register(
    SRCS "esp32_node.c"
    INCLUDE_DIRS "."
    REQUIRES nvs_flash esp_wifi esp_netif esp_event driver json lwip espressif__coap
)
