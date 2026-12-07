document.addEventListener("DOMContentLoaded", function () {
    const form = document.querySelector("#content-main form");

    // Run only on SeaShipment add/change form.
    if (!form || !form.querySelector(".sea-admin-tab")) {
        return;
    }

    // --------------------------------------------------------
    // Helpers
    // --------------------------------------------------------

    function getField(name) {
        return (
            form.querySelector(`#id_${name}`) ||
            form.querySelector(`[name="${name}"]`)
        );
    }

    function getValue(name) {
        const fields = form.querySelectorAll(`[name="${name}"]`);

        if (!fields.length) {
            return "";
        }

        const firstField = fields[0];

        if (firstField.type === "radio") {
            const checked = form.querySelector(
                `input[name="${name}"]:checked`
            );

            return checked ? checked.value : "";
        }

        return firstField.value || "";
    }

    function setValue(name, value) {
        const fields = form.querySelectorAll(`[name="${name}"]`);

        if (!fields.length) {
            return;
        }

        if (fields[0].type === "radio") {
            fields.forEach(function (field) {
                field.checked = field.value === value;
            });

            return;
        }

        fields[0].value = value;
    }

    function getFieldRow(name) {
        const field = getField(name);

        if (!field) {
            return null;
        }

        return (
            field.closest(`.form-row.field-${name}`) ||
            field.closest(`.field-${name}`) ||
            field.closest(".form-row") ||
            field.closest(".form-field")
        );
    }

    // Get the visible text of the currently selected option.
    function getSelectedText(fieldName) {
        const field = getField(fieldName);

        if (!field || field.tagName !== "SELECT") {
            return "";
        }

        const selectedOption = field.options[field.selectedIndex];

        if (!selectedOption || !selectedOption.value) {
            return "";
        }

        return selectedOption.textContent.trim();
    }

    // --------------------------------------------------------
    // 1. LCL: Force MBL/HBL to Telex
    // --------------------------------------------------------

    function setOriginalOptionDisabled(fieldName, disabled) {
        const fields = form.querySelectorAll(`[name="${fieldName}"]`);

        if (!fields.length) {
            return;
        }

        if (fields[0].type === "radio") {
            const originalRadio = Array.from(fields).find(
                field => field.value === "original"
            );

            if (originalRadio) {
                originalRadio.disabled = disabled;
            }

            return;
        }

        if (fields[0].tagName === "SELECT") {
            const originalOption = Array.from(fields[0].options).find(
                option => option.value === "original"
            );

            if (originalOption) {
                originalOption.disabled = disabled;
            }
        }
    }

    function updateBLTypes() {
        const isLCL = getValue("mode") === "lcl";

        ["mbl_type", "hbl_type"].forEach(function (fieldName) {
            setOriginalOptionDisabled(fieldName, isLCL);

            if (isLCL && getValue(fieldName) === "original") {
                setValue(fieldName, "telex");
            }
        });
    }

    // --------------------------------------------------------
    // 2. Original BL Alarm visibility
    // --------------------------------------------------------

    function updateOriginalBLAlarmVisibility() {
        const alarmRow = getFieldRow("original_bl_alarm_weeks");

        if (!alarmRow) {
            console.warn(
                "SeaShipment: original_bl_alarm_weeks row not found."
            );
            return;
        }

        const mblType = getValue("mbl_type");
        const shouldShow = mblType === "original";

        alarmRow.hidden = !shouldShow;
        alarmRow.style.display = shouldShow ? "" : "none";
    }

    // --------------------------------------------------------
    // 3. POL -> Place of Receipt
    //    POD -> Final Destination
    // --------------------------------------------------------

    function setupDestinationAutoFill(sourceField, targetField) {
        const source = getField(sourceField);
        const target = getField(targetField);

        if (!source || !target) {
            console.warn(
                `SeaShipment: ${sourceField} or ${targetField} field not found.`
            );
            return;
        }

        // Last value inserted automatically by this function.
        let lastAutoFilledValue = null;

        // An existing value is considered manually provided.
        let manuallyEdited = Boolean(target.value.trim());

        function updateDestination(selectedText = null) {
            const currentValue = target.value.trim();

            // Do not overwrite a manually entered value.
            if (manuallyEdited && currentValue) {
                return;
            }

            // Preserve existing values that were not auto-filled.
            if (
                currentValue &&
                currentValue !== lastAutoFilledValue
            ) {
                return;
            }

            // Prefer Select2 event text; otherwise read the selected option.
            const destinationText = (
                selectedText || getSelectedText(sourceField)
            ).trim();

            if (!destinationText) {
                return;
            }

            target.value = destinationText;
            lastAutoFilledValue = destinationText;
            manuallyEdited = false;
        }

        // Track manual edits to the destination field.
        target.addEventListener("input", function () {
            const currentValue = target.value.trim();

            if (!currentValue) {
                manuallyEdited = false;
                return;
            }

            manuallyEdited = currentValue !== lastAutoFilledValue;
        });

        target.addEventListener("change", function () {
            const currentValue = target.value.trim();

            if (!currentValue) {
                manuallyEdited = false;
                return;
            }

            manuallyEdited = currentValue !== lastAutoFilledValue;
        });

        // Native change event.
        source.addEventListener("change", function () {
            updateDestination();
        });

        // Django Admin Select2 events.
        if (window.django && window.django.jQuery) {
            const $ = window.django.jQuery;

            // Handles Select2 selection.
            $(source).on("select2:select", function (event) {
                const selectedText =
                    event.params &&
                    event.params.data &&
                    event.params.data.text
                        ? event.params.data.text
                        : null;

                updateDestination(selectedText);
            });

            // Handles changes triggered through jQuery.
            $(source).on("change", function () {
                updateDestination();
            });
        }

        // Initial population when the form loads.
        updateDestination();
    }


    // --------------------------------------------------------
    // 4. SeaCharge: Live amount calculation
    //    amount = qty * unit_price
    // --------------------------------------------------------

    function calculateChargeAmount(row) {
        if (!row || row.classList.contains("empty-form")) {
            return;
        }

        const qtyField = row.querySelector('[name$="-qty"]');
        const unitPriceField = row.querySelector(
            '[name$="-unit_price"]'
        );

        const amountDisplay = row.querySelector(
            ".field-amount p"
        );

        if (!qtyField || !unitPriceField || !amountDisplay) {
            return;
        }

        const qty = Number(qtyField.value || 0);
        const unitPrice = Number(unitPriceField.value || 0);

        if (!Number.isFinite(qty) || !Number.isFinite(unitPrice)) {
            amountDisplay.textContent = "0.00";
            return;
        }

        const amount = qty * unitPrice;

        amountDisplay.textContent = amount.toFixed(2);
    }

    function handleChargeInput(event) {
        const field = event.target;

        if (
            !field.name ||
            (
                !field.name.endsWith("-qty") &&
                !field.name.endsWith("-unit_price")
            )
        ) {
            return;
        }

        const row = field.closest("tr.dynamic-charges");

        if (!row) {
            return;
        }

        calculateChargeAmount(row);
    }

    // Event delegation for existing and newly added rows.
    form.addEventListener("input", handleChargeInput);
    form.addEventListener("change", handleChargeInput);

    // Initial calculation for existing rows.
    form.querySelectorAll("tr.dynamic-charges:not(.empty-form)")
        .forEach(function (row) {
            calculateChargeAmount(row);
        });


    // --------------------------------------------------------
    // 5. Event listeners
    // --------------------------------------------------------

    form.addEventListener("change", function (event) {
        const field = event.target;

        if (field.name === "mode") {
            updateBLTypes();
            updateOriginalBLAlarmVisibility();
        }

        if (field.name === "mbl_type") {
            updateOriginalBLAlarmVisibility();
        }
    });

    // --------------------------------------------------------
    // 6. Initialization
    // --------------------------------------------------------

    setupDestinationAutoFill("pol", "place_of_receipt");
    setupDestinationAutoFill("pod", "final_destination");

    updateBLTypes();
    updateOriginalBLAlarmVisibility();
});