/* SPDX-License-Identifier: AGPL-3.0-or-later */
i18n.ready.then(() => ui.status).then((status) => { document.getElementById('version').textContent = status.version; });
