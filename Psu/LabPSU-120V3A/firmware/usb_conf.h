#ifndef __USB_CONF_H
#define __USB_CONF_H
#include "at32f415_usb.h"
#include "at32f415.h"
#define USE_OTG_DEVICE_MODE
#define USB_VBUS_IGNORE          /* PA9 is tied high on the board (needed by early silicon) */
#define USB_ID                0
#define USBD_RX_SIZE          128
#define USBD_EP0_TX_SIZE      24
#define USBD_EP1_TX_SIZE      20
#define USBD_EP2_TX_SIZE      20
#define USBD_EP3_TX_SIZE      20
#define USB_EPT_MAX_NUM       4
#define USB_VIRTUAL_COMPORT
void usb_delay_ms(uint32_t ms);
void usb_delay_us(uint32_t us);
#endif
