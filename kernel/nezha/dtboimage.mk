# SPDX-License-Identifier: Apache-2.0

# Build the overlay table and the merged vendor_boot base trees together.
nezha_dts_dir := $(TARGET_KERNEL_SOURCE)-devicetrees
nezha_dt_module_dir := $(TARGET_KERNEL_EXT_MODULE_ROOT)/qcom/opensource
nezha_dt_includes := $(TARGET_KERNEL_SOURCE)/include/dt-bindings \
    $(nezha_dts_dir)/bindings $(nezha_dts_dir)/qcom \
    $(nezha_dt_module_dir)/audio-kernel/include/bindings \
    $(nezha_dt_module_dir)/camera-kernel/dt-bindings \
    $(nezha_dt_module_dir)/synx-kernel/dt-bindings
nezha_dt_inputs := $(shell find -L $(nezha_dt_includes) -type f \( \
    -name '*.dts' -o -name '*.dtsi' -o -name '*.dtso' -o -name '*.h' -o -name 'Makefile*' \) -print)

nezha_mkdtboimg := $(HOST_OUT_EXECUTABLES)/mkdtboimg$(HOST_EXECUTABLE_SUFFIX)
nezha_dt_kbuild := $(addprefix $(TARGET_KERNEL_SOURCE)/,Makefile arch/arm64/boot/dts/Makefile \
    scripts/Makefile.build scripts/Makefile.lib scripts/Makefile.dtbs)
nezha_dtc_dir := $(TARGET_KERNEL_SOURCE)/scripts/dtc
nezha_dtc_srcs := $(wildcard $(nezha_dtc_dir)/Makefile $(nezha_dtc_dir)/*.[chly] $(nezha_dtc_dir)/libfdt/*.[ch])

$(BOARD_PREBUILT_DTBOIMAGE): $(nezha_mkdtboimg) $(DTC) $(BOARD_DTBO_CFG) $(ALL_KERNEL_DEFCONFIG_SRCS) \
    $(nezha_dt_kbuild) $(nezha_dtc_srcs) $(nezha_dts_dir)/Makefile $(nezha_dt_inputs) \
    $(BOARD_CUSTOM_DTBOIMG_MK)
	@echo "Building Nezha DTBs and DTBO table"
	$(hide) mkdir -p "$(DTBO_OUT)"
	$(call make-dtbo-target,$(KERNEL_DEFCONFIG))
	$(call make-dtbo-target,$(TARGET_KERNEL_DTB))
	$(hide) $(nezha_mkdtboimg) cfg_create "$@.tmp" "$(BOARD_DTBO_CFG)" -d "$(DTBO_OUT)/arch/$(KERNEL_ARCH)/boot/dts" && mv -f "$@.tmp" "$@"
