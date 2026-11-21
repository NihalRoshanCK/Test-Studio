<script setup>
import { toasts, dismiss } from "../toast";
import { CheckCircle2, XCircle, Info } from "lucide-vue-next";
const icon = { success: CheckCircle2, error: XCircle, info: Info };
</script>
<template>
	<div class="pointer-events-none fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2" aria-live="polite">
		<TransitionGroup enter-from-class="opacity-0 translate-y-2" enter-active-class="transition duration-200" leave-to-class="opacity-0" leave-active-class="transition duration-150">
			<div v-for="t in toasts" :key="t.id" class="pointer-events-auto flex items-start gap-2.5 rounded-md border border-line bg-panel p-3 text-sm shadow-pop">
				<component :is="icon[t.kind] || Info" class="mt-0.5 h-4 w-4 shrink-0" :class="{ 'text-pass': t.kind === 'success', 'text-fail': t.kind === 'error', 'text-run': t.kind === 'info' }" />
				<span class="min-w-0 flex-1 whitespace-pre-line break-words">{{ t.message }}</span>
				<button v-if="t.action" class="-my-1 shrink-0 rounded px-2 py-1 text-sm font-medium text-brand hover:bg-brand/10" @click="t.action.run(); dismiss(t)">{{ t.action.label }}</button>
			</div>
		</TransitionGroup>
	</div>
</template>
