# Needs arm-none-eabi-gcc, dfu-util and Artery's library:
#   git clone https://github.com/ArteryTek/AT32F415_Firmware_Library
#   make SDK=/path/to/AT32F415_Firmware_Library
SDK ?= ../../../../AT32F415_Firmware_Library
B ?= build
CMSIS = $(SDK)/libraries/cmsis/cm4
DRV   = $(SDK)/libraries/drivers
USB   = $(SDK)/middlewares/usb_drivers
CDC   = $(SDK)/middlewares/usbd_class/cdc
CFLAGS = -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Os -g -ffunction-sections -fdata-sections -ffreestanding -fno-builtin -include stddef.h \
         -Wall -DAT32F415CBT7 -DUSE_STDPERIPH_DRIVER -Iinclude -I. -I$(CMSIS)/core_support -I$(CMSIS)/device_support \
         -I$(DRV)/inc -I$(USB)/inc -I$(CDC)
SRC = main.c $(CMSIS)/device_support/system_at32f415.c \
      $(addprefix $(DRV)/src/at32f415_,crm.c gpio.c tmr.c adc.c flash.c usb.c misc.c) \
      $(addprefix $(USB)/src/,usb_core.c usbd_core.c usbd_int.c usbd_sdr.c) $(CDC)/cdc_class.c $(CDC)/cdc_desc.c
OBJ = $(addprefix $(B)/,$(notdir $(SRC:.c=.o))) $(B)/startup.o
LD  = $(B)/at32f415xB.ld
vpath %.c $(sort $(dir $(SRC)))

all: $(B)/psu.bin
# the vendor script discards members of libc.a, which a bare toolchain does not have
$(LD): $(CMSIS)/device_support/startup/gcc/linker/AT32F415xB_FLASH.ld | $(B)
	sed '/\/DISCARD\//,/}/d' $< > $@
$(B)/%.o: %.c | $(B)
	arm-none-eabi-gcc $(CFLAGS) -c $< -o $@
$(B)/startup.o: $(CMSIS)/device_support/startup/gcc/startup_at32f415.s | $(B)
	arm-none-eabi-gcc $(CFLAGS) -c $< -o $@
$(B)/psu.elf: $(OBJ) | $(LD)
	arm-none-eabi-gcc $(CFLAGS) -nostdlib -Wl,--gc-sections -T$(LD) $(OBJ) -lgcc -o $@
	arm-none-eabi-size $@
$(B)/psu.bin: $(B)/psu.elf
	arm-none-eabi-objcopy -O binary $< $@
# hold BOOT, tap RESET (or plug in USB), then:
flash: $(B)/psu.bin
	dfu-util -a 0 -d 2e3c:df11 -s 0x08000000:leave -D $<
$(B):
	mkdir -p $(B)
clean:
	rm -rf $(B)
