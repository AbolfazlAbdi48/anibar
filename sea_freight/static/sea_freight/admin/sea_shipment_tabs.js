document.addEventListener("DOMContentLoaded", function () {
    const fieldsets = Array.from(
        document.querySelectorAll(
            "#content-main form .sea-admin-tab"
        )
    );

    if (fieldsets.length === 0) {
        return;
    }

    const firstFieldset = fieldsets[0];
    const form = firstFieldset.closest("form");

    if (!form) {
        return;
    }

    // Prevent duplicate initialization.
    if (form.querySelector(".sea-admin-tabs")) {
        return;
    }

    const tabs = document.createElement("div");
    tabs.className = "sea-admin-tabs";
    tabs.setAttribute("role", "tablist");
    tabs.setAttribute("aria-label", "Sea Shipment sections");

    const tabButtons = [];

    function activateTab(index) {
        fieldsets.forEach(function (fieldset, i) {
            const isActive = i === index;

            fieldset.hidden = !isActive;
            tabButtons[i].classList.toggle("active", isActive);
            tabButtons[i].setAttribute(
                "aria-selected",
                String(isActive)
            );
            tabButtons[i].tabIndex = isActive ? 0 : -1;
        });
    }

    fieldsets.forEach(function (fieldset, index) {
        const heading = fieldset.querySelector(":scope > h2");

        if (!heading) {
            return;
        }

        const title = heading.textContent.trim();
        const button = document.createElement("button");

        button.type = "button";
        button.className = "sea-admin-tab-button";
        button.textContent = title;
        button.setAttribute("role", "tab");
        button.setAttribute("aria-selected", "false");
        button.setAttribute(
            "aria-controls",
            `sea-admin-panel-${index}`
        );
        button.id = `sea-admin-tab-${index}`;

        fieldset.id = `sea-admin-panel-${index}`;
        fieldset.setAttribute("role", "tabpanel");
        fieldset.setAttribute(
            "aria-labelledby",
            button.id
        );

        button.addEventListener("click", function () {
            activateTab(index);
        });

        button.addEventListener("keydown", function (event) {
            let nextIndex = index;

            if (event.key === "ArrowRight") {
                nextIndex = (index + 1) % tabButtons.length;
            } else if (event.key === "ArrowLeft") {
                nextIndex =
                    (index - 1 + tabButtons.length) %
                    tabButtons.length;
            } else if (event.key === "Home") {
                nextIndex = 0;
            } else if (event.key === "End") {
                nextIndex = tabButtons.length - 1;
            } else {
                return;
            }

            event.preventDefault();
            activateTab(nextIndex);
            tabButtons[nextIndex].focus();
        });

        tabButtons.push(button);
        tabs.appendChild(button);

        heading.hidden = true;
    });

    if (tabButtons.length === 0) {
        return;
    }

    firstFieldset.parentNode.insertBefore(
        tabs,
        firstFieldset
    );

    // Move Arrival Notice inlines into Tab 5.
    const arrivalNoticeTab = fieldsets.find(function (fieldset) {
        const heading = fieldset.querySelector(":scope > h2");

        return heading &&
            heading.textContent.trim() === "Arrival Notice";
    });

    if (arrivalNoticeTab) {
        const inlineIds = [
            "arrival_notice-group",
            "arrival_notice_charges-group",
            "arrival_notice_deposits-group",
        ];

        inlineIds.forEach(function (id) {
            const inlineGroup = form.querySelector(`#${id}`);

            if (inlineGroup) {
                arrivalNoticeTab.appendChild(inlineGroup);
            }
        });
    }

    // Move Demurrage inline into Tab 6.
    const demurrageTab = fieldsets.find(function (fieldset) {
        return fieldset.classList.contains("sea-admin-tab-demurrage");
    });

    if (demurrageTab) {
        const demurrageInline = form.querySelector("#demurrage-group");

        if (demurrageInline) {
            demurrageTab.appendChild(demurrageInline);
        }
    }

    // Move Cheque & Deposit inline into Tab 7.
    const chequeTab = fieldsets.find(function (fieldset) {
        return fieldset.classList.contains("sea-admin-tab-cheque");
    });

    if (chequeTab) {
        const chequeInline = form.querySelector("#cheque_deposit-group");

        if (chequeInline) {
            chequeTab.appendChild(chequeInline);
        }
    }

    // Move Payment Status inline into Tab 8.
    const paymentStatusTab = fieldsets.find(function (fieldset) {
        return fieldset.classList.contains("sea-admin-tab-payment");
    });

    if (paymentStatusTab) {
        const paymentStatusInline = form.querySelector("#payment_status-group");

        if (paymentStatusInline) {
            paymentStatusTab.appendChild(paymentStatusInline);
        }
    }

    activateTab(0);
});
