import { reactive } from "vue";

export const toasts = reactive([]);
let id = 0;
// action: optional { label, run } shown as a button, e.g. Undo
export function toast(message, kind = "info", ms = 3500, action = null) {
	const t = { id: ++id, message, kind, action };
	toasts.push(t);
	setTimeout(() => dismiss(t), ms);
}
export function dismiss(t) { const i = toasts.indexOf(t); if (i >= 0) toasts.splice(i, 1); }
export const toastError = (e) => toast(e?.message || String(e), "error", 6000);
