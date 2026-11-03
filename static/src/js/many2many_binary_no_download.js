/** @odoo-module alias=ordem_servico/many2many_binary_no_download **/

import { Many2ManyBinaryField } from "@web/views/fields/many2many_binary/many2many_binary_field";
import { patch } from "@web/core/utils/patch";

patch(Many2ManyBinaryField.prototype, "many2many_binary_custom_preview", {
    setup() {
        this._super();
        console.log("✅ many2many_binary_no_download com botão 🔍 carregado");

        const waitAndPatch = () => {
            if (!this.el) return requestAnimationFrame(waitAndPatch);

            const cards = this.el.querySelectorAll(".o_field_many2many_binary_card");
            if (!cards.length) return requestAnimationFrame(waitAndPatch);

            cards.forEach((card) => {
                const downloadLink = card.querySelector("a.o_field_many2many_binary_download");
                const id = downloadLink?.dataset.id || downloadLink?.href?.match(/\/web\/content\/(\d+)/)?.[1];
                if (!id) return;

                const previewUrl = `/web/binary/custom_download?id=${id}`;

                // Atualiza o link de download para usar visualização
                if (downloadLink) {
                    downloadLink.href = previewUrl;
                    downloadLink.onclick = (e) => {
                        e.preventDefault();
                        window.open(previewUrl, "_blank");
                    };
                }

                // Cria botão 🔍 se ainda não existir
                const header = card.querySelector(".o_field_many2many_binary_card_header");
                if (header && !header.querySelector(".oe_preview_button")) {
                    const previewBtn = document.createElement("a");
                    previewBtn.className = "oe_preview_button";
                    previewBtn.title = "Visualizar";
                    previewBtn.innerText = "🔍";
                    previewBtn.style.marginLeft = "6px";
                    previewBtn.style.cursor = "pointer";
                    previewBtn.onclick = (e) => {
                        e.preventDefault();
                        window.open(previewUrl, "_blank");
                    };
                    header.appendChild(previewBtn);
                }

                // Também permite clicar no nome do anexo
                if (header) {
                    header.style.cursor = "pointer";
                    header.onclick = (e) => {
                        e.preventDefault();
                        window.open(previewUrl, "_blank");
                    };
                }
            });

            console.log("🔗 Patch de visualização e botão 🔍 aplicados ✅");
        };

        requestAnimationFrame(waitAndPatch);
    },

    _openAttachment(ev, attachment) {
        ev.preventDefault();
        const id = attachment?.id;
        if (id) {
            const url = `/web/binary/custom_download?id=${id}`;
            console.log(`📄 Abrindo preview para ID ${id}`);
            window.open(url, "_blank");
        }
    },
});
