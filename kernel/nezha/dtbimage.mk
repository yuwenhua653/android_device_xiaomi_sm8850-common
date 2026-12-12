# SPDX-License-Identifier: Apache-2.0

# OS4 vendor_boot contains a flat concatenation in Kbuild's published order.
# The nested nezha-soc-base intermediates have the same names as final DTBs.
$(INSTALLED_DTBIMAGE_TARGET): $(BOARD_PREBUILT_DTBOIMAGE) $(BOARD_CUSTOM_DTBIMG_MK)
	@echo "Packing Nezha vendor_boot base DTBs"
	$(hide) set -e; \
	    set --; \
	    while IFS= read -r dt; do \
	        case "$$dt" in *.dtb) set -- "$$@" "$(DTBO_OUT)/$$dt";; esac; \
	    done < "$(DTBO_OUT)/arch/$(KERNEL_ARCH)/boot/dts/vendor/qcom/dtbs-list"; \
	    [ "$$#" -eq 12 ] || { echo "Expected 12 Nezha base DTBs, found $$#" >&2; exit 1; }; \
	    cat "$$@" > "$@.tmp" && mv -f "$@.tmp" "$@"
