# SPDX-License-Identifier: Apache-2.0
# Included only by source-built products. Keep image assembly and partition
# load lists in the board fragments, where their order can differ.
TARGET_KERNEL_SOURCE := kernel/xiaomi/sm8850
TARGET_KERNEL_VERSION := 6.12
TARGET_KERNEL_CONFIG := \
    gki_defconfig \
    vendor/canoe_GKI.config \
    vendor/$(PRODUCT_DEVICE)_GKI.config
TARGET_KERNEL_EXT_MODULE_ROOT := $(TARGET_KERNEL_SOURCE)-modules

# Each catalog is in dependency order. Do not sort before modpost.
sm8850_module_list := $(TARGET_KERNEL_EXT_MODULE_ROOT)/android/$(PRODUCT_DEVICE)-native/external-modules.list
sm8850_native_modules := $(strip $(shell cat $(sm8850_module_list)))
ifeq ($(sm8850_native_modules),)
$(error Missing or empty SM8850 module catalog: $(sm8850_module_list))
endif

ifeq ($(PRODUCT_DEVICE),nezha)
# Keep extra targets supplied by the product, without building a group twice.
TARGET_KERNEL_EXT_MODULES := $(sm8850_native_modules) \
    $(filter-out $(sm8850_native_modules) $(addsuffix :kbuild,$(sm8850_native_modules)),$(TARGET_KERNEL_EXT_MODULES))
else
TARGET_KERNEL_EXT_MODULES := $(sm8850_native_modules)
endif
