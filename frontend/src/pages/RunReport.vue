<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ArrowLeft, Download, RotateCcw, PencilLine, ImageOff, Film, Wrench, BadgeCheck } from "lucide-vue-next";
import StatusBadge from "../components/StatusBadge.vue";
import RunRibbon from "../components/RunRibbon.vue";
import Sentence from "../components/Sentence.vue";
import { api } from "../api";
import { toastError, toast } from "../toast";
import { ago, ms, DONE, statusTone } from "../format";

const route = useRoute();
const router = useRouter();
const run = ref(null);
const selected = ref(null);
const live = ref(null); // latest frame while the run is in progress
const showVideo = ref(!!route.query.video); // the Runs list's video link opens straight on the player
const player = ref(null);
// picking a step in the timeline moves the video to where that step starts (runs recorded with step times)
function seek() {
	const at = step.value?.video_at_ms;
	if (player.value && at != null) player.value.currentTime = at / 1000;
}
function pick(no) { selected.value = String(no); seek(); }  // seek even when the step was already selected
// chapters: a mark per step on a strip under the video; while it plays, the step list follows it
const length = ref(0);
const chapters = computed(() => (run.value?.steps || []).filter((s) => s.video_at_ms != null && s.status !== "Skipped"));
function follow() {
	const t = (player.value?.currentTime || 0) * 1000;
	const at = chapters.value.filter((s) => s.video_at_ms <= t).at(-1);
	if (at && String(at.step_no) !== selected.value && !player.value.paused) selected.value = String(at.step_no);
}
let seq = 0;
let timer = null;

async function load() {
	clearTimeout(timer);
	try {
		run.value = await api.getRun(route.params.name);
		if (!selected.value) {
			const failed = run.value.steps.find((s) => s.status === "Failed") || run.value.steps.find((s) => s.status === "Known Issue");
			selected.value = String((failed || run.value.steps.find((s) => s.screenshot) || run.value.steps.at(-1) || {}).step_no || "");
		}
	} catch (e) { toastError(e); }
	if (run.value && !DONE.includes(run.value.status)) {
		try {
			const m = await api.runPoll(run.value.name, seq);
			if (m.frame) { seq = m.frame.seq; live.value = m.frame; }
		} catch { /* the report still updates without frames */ }
		timer = setTimeout(load, 600);
	} else live.value = null;
}
onMounted(load);
onBeforeUnmount(() => clearTimeout(timer));
watch(() => route.params.name, () => { run.value = null; selected.value = null; live.value = null; seq = 0; load(); });

const step = computed(() => run.value?.steps.find((s) => String(s.step_no) === selected.value));
const shot = computed(() => step.value?.screenshot || [...(run.value?.steps || [])].reverse().find((s) => s.screenshot && parseFloat(s.step_no) <= parseFloat(selected.value))?.screenshot);
// duration trend over the test's last runs: an SVG polyline, latest point on the right
const timings = ref(null);
watch(() => run.value?.test_case, async (tc) => { if (tc) try { timings.value = await api.stepTimings(tc); } catch (e) { /* trend is optional */ } });
function trend(values) {
	const v = (values || []).map((x) => x ?? 0);
	if (v.filter(Boolean).length < 2) return "";
	const max = Math.max(...v) || 1;
	return v.map((x, i) => `${((i / (v.length - 1)) * 48).toFixed(1)},${(14 - (x / max) * 12).toFixed(1)}`).join(" ");
}
const counts = computed(() => ["Passed", "Known Issue", "Failed", "Skipped"].map((s) => [s, (run.value?.steps || []).filter((x) => x.status === s).length]));
// after a failure: where to fix it, whether it is new, and a way to accept it as known
const failedStep = computed(() => run.value?.steps.find((s) => s.status === "Failed") || run.value?.steps.find((s) => s.status === "Known Issue"));
const failing = computed(() => ["Failed", "Error"].includes(run.value?.status));
function topStep(no) { return parseInt(String(no).split(":").pop(), 10); }  // "2:3.1" (row 2, snippet step) -> step 3 of the test
const history = ref([]);
watch(() => run.value?.test_case, async (tc) => { if (tc) try { history.value = await api.listRuns({ test_case: tc, limit: 30 }); } catch (e) { /* optional */ } });
const before = computed(() => { const i = history.value.findIndex((r) => r.name === run.value?.name); return i < 0 ? [] : history.value.slice(i + 1).filter((r) => DONE.includes(r.status)); });
const lastPass = computed(() => before.value.find((r) => r.status === "Passed"));
const recentFails = computed(() => before.value.slice(0, 5).filter((r) => ["Failed", "Error"].includes(r.status)).length);
const marking = ref(false);
async function markKnown(s) {
	marking.value = true;
	try {
		const doc = await api.getDoc("Test Case", run.value.test_case);
		const row = doc.steps?.[topStep(s.step_no) - 1];
		if (!row || row.action !== s.action) throw new Error("The test changed since this run. Open the step and set Known failure there.");
		row.known_issue = String(s.error || "").split("\n")[0].trim().slice(0, 140);
		await api.save(doc);
		toast("This failure is now a known issue. Run again to check.", "success");
	} catch (e) { toastError(e); } finally { marking.value = false; }
}
const slowest = computed(() => [...(run.value?.steps || [])].filter((s) => s.status === "Passed").sort((a, b) => (b.duration_ms || 0) - (a.duration_ms || 0)).slice(0, 3));
async function rerun() {
	try {
		await api.runCase(run.value.test_case, false, [], run.value.run_as);  // the same user as this run
		toast("Run queued", "info");
		router.push({ name: "runs", query: { test: run.value.test_case } });
	} catch (e) { toastError(e); }
}
</script>

<template>
	<div v-if="run" class="flex h-full min-h-0 flex-col">
		<header class="border-b border-line bg-panel px-4 pb-4 pt-5 sm:px-8">
			<router-link :to="{ name: 'runs' }" class="inline-flex items-center gap-1 text-sm text-muted hover:text-ink"><ArrowLeft class="h-4 w-4" />Runs</router-link>
			<div class="mt-2 flex flex-wrap items-start gap-x-4 gap-y-2">
				<div class="flex min-w-[min(100%,18rem)] flex-1 flex-wrap items-center gap-x-3 gap-y-1"><h1 class="page-title">{{ run.title }}</h1><StatusBadge :status="run.status" /><span v-if="run.run_as" class="pill">as {{ run.run_as }}</span><span v-if="trend(timings?.totals)" class="flex items-center gap-1.5 text-xs text-muted" :title="`Total time of the last ${timings.totals.length} runs`"><svg class="h-4 w-12 text-brand" viewBox="0 0 48 16" aria-hidden="true"><polyline :points="trend(timings.totals)" fill="none" stroke="currentColor" stroke-width="1.5" /></svg>last {{ timings.totals.length }} runs</span></div>
				<div class="flex flex-wrap gap-1.5">
					<button v-if="run.video" class="btn-outline" :aria-pressed="showVideo" @click="showVideo = !showVideo"><Film class="h-4 w-4" />{{ showVideo ? "Screenshots" : "Video" }}</button>
					<a v-if="run.trace" class="btn-outline" :href="run.trace" download title="Open with npx playwright show-trace, or drop it on trace.playwright.dev"><Download class="h-4 w-4" />Trace</a>
					<router-link v-if="failing && failedStep" class="btn-primary" :to="{ name: 'test', params: { name: run.test_case }, query: { step: topStep(failedStep.step_no) } }"><Wrench class="h-4 w-4" />Fix step {{ topStep(failedStep.step_no) }}</router-link>
					<router-link v-else class="btn-outline" :to="{ name: 'test', params: { name: run.test_case } }"><PencilLine class="h-4 w-4" />Edit test</router-link>
					<button :class="failing ? 'btn-outline' : 'btn-primary'" @click="rerun"><RotateCcw class="h-4 w-4" />Run again</button>
				</div>
			</div>
			<p class="mt-1 text-sm text-muted">
				{{ run.name }} in {{ run.suite }}, {{ run.browser }}, {{ ago(run.started_at || run.creation) }}<template v-if="DONE.includes(run.status)">, took {{ ms(run.duration_ms) }}</template>.
				<span v-for="[k, n] in counts" :key="k" class="ml-3"><span class="font-medium tabular-nums" :class="{ 'text-pass': k === 'Passed' && n, 'text-fail': k === 'Failed' && n, 'text-warn': k === 'Known Issue' && n }">{{ n }}</span> {{ k.toLowerCase() }}</span>
			</p>
			<p v-if="failing && history.length" class="mt-1 text-sm text-muted">
				<template v-if="lastPass">Last passed <router-link class="text-brand hover:underline" :to="{ name: 'run', params: { name: lastPass.name } }">{{ lastPass.name }}</router-link>, {{ ago(lastPass.started_at || lastPass.creation) }}.</template>
				<template v-else-if="before.length">Has not passed in the last {{ before.length }} runs.</template>
				<template v-else>First run of this test.</template>
				<template v-if="before.length"> {{ recentFails ? `Also failed in ${recentFails} of the previous ${Math.min(5, before.length)} runs.` : 'New failure: the previous runs did not fail.' }}</template>
			</p>
		</header>
		<RunRibbon :results="run.steps" :total="0" :selected="selected" @select="pick($event)" />
		<div class="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(340px,440px)_1fr]">
			<ol class="min-h-0 overflow-y-auto border-r border-line bg-panel py-2" aria-label="Steps">
				<li v-for="(s, i) in run.steps" :key="s.step_no">
					<p v-if="s.group && s.group !== run.steps[i - 1]?.group" class="px-5 pb-1 pt-3 text-xs font-semibold text-muted">{{ s.group }}</p>
					<button class="flex w-full items-start gap-3 px-5 py-2 text-left transition-colors"
						:class="selected === String(s.step_no) ? 'bg-brand/[0.08]' : 'hover:bg-sunk/60'" :aria-current="selected === String(s.step_no)" @click="pick(s.step_no)">
						<span class="mt-1.5 h-2 w-2 shrink-0 rounded-full" :class="s.status === 'Skipped' || !s.status ? 'bg-line' : `bg-${statusTone(s.status)}`" />
						<span class="w-8 shrink-0 font-mono text-xs leading-6 text-faint">{{ s.step_no }}</span>
						<span class="min-w-0 flex-1">
							<span class="block text-sm"><Sentence :step="s" /></span>
							<span v-if="s.error" class="mt-1 block whitespace-pre-wrap font-mono text-xs" :class="s.status === 'Failed' ? 'text-fail' : 'text-warn'">{{ s.error }}</span>
						</span>
						<svg v-if="trend(timings?.steps[s.step_no])" class="mt-1.5 h-4 w-12 shrink-0 text-faint" viewBox="0 0 48 16" aria-hidden="true"><polyline :points="trend(timings.steps[s.step_no])" fill="none" stroke="currentColor" stroke-width="1.25" /></svg>
						<span class="shrink-0 text-xs leading-6 tabular-nums text-faint" :title="timings?.steps[s.step_no] ? `Last runs: ${timings.steps[s.step_no].map((x) => ms(x)).join(', ')}` : ''">{{ s.status === 'Skipped' ? 'skipped' : ms(s.duration_ms) }}</span>
					</button>
					<div v-if="selected === String(s.step_no) && s.status === 'Failed' && failing" class="flex flex-wrap gap-1.5 pb-2 pl-[4.75rem] pr-5">
						<router-link class="btn-outline h-7 text-xs" :to="{ name: 'test', params: { name: run.test_case }, query: { step: topStep(s.step_no) } }"><Wrench class="h-3.5 w-3.5" />Fix this step</router-link>
						<button v-if="!String(s.step_no).includes('.')" class="btn-ghost h-7 text-xs" :disabled="marking" title="Record this failure as expected: next time it shows as a known issue and the run is not failed" @click="markKnown(s)"><BadgeCheck class="h-3.5 w-3.5" />Mark as known issue</button>
					</div>
				</li>
				<li v-if="!run.steps.length" class="px-5 py-10 text-center text-sm text-muted">{{ DONE.includes(run.status) ? 'No steps ran.' : 'Waiting for the browser…' }}</li>
			</ol>
			<div class="min-h-0 overflow-auto bg-sunk/60 p-6">
				<p v-if="run.status !== 'Error' && (run.error || '').includes('Not saved:')" class="mb-4 rounded-md bg-panel p-3 text-xs text-warn ring-1 ring-warn/30">{{ run.error.slice(run.error.indexOf('Not saved:')) }}</p>
				<pre v-if="run.status === 'Error' && run.error" class="mb-4 max-h-60 overflow-auto rounded-md bg-panel p-4 font-mono text-xs text-fail ring-1 ring-fail/20">{{ run.error }}</pre>
				<figure v-if="showVideo && run.video" class="mx-auto max-w-6xl">
					<video ref="player" :src="run.video" controls autoplay class="w-full rounded-md bg-black shadow-pop ring-1 ring-line" :aria-label="`Video of ${run.name}`" @loadedmetadata="length = player.duration * 1000" @timeupdate="follow" />
					<div v-if="length && chapters.length" class="relative mt-2 h-5" aria-label="Steps in the video">
						<div class="absolute inset-x-0 top-2 h-1 rounded-full bg-line" />
						<button v-for="c in chapters" :key="c.step_no" class="absolute top-0.5 h-4 w-1.5 -translate-x-1/2 rounded-sm transition-transform hover:scale-y-125"
							:class="[c.status === 'Failed' ? 'bg-fail' : c.status === 'Known Issue' ? 'bg-warn' : 'bg-brand/70', selected === String(c.step_no) && 'ring-2 ring-brand ring-offset-1']"
							:style="{ left: `${Math.min(100, (c.video_at_ms / length) * 100)}%` }" :title="`Step ${c.step_no}`" :aria-label="`Go to step ${c.step_no}`" @click="pick(c.step_no)" />
					</div>
					<figcaption class="mt-2 text-xs text-muted">The whole run, as the browser saw it. <a :href="run.video" download class="text-brand hover:underline">Download</a></figcaption>
				</figure>
				<figure v-else-if="live" class="mx-auto max-w-4xl">
					<div class="relative">
						<img :src="'data:image/jpeg;base64,' + live.img" alt="Live view of the running test" class="w-full rounded-md bg-white shadow-pop ring-1 ring-line" />
						<span class="absolute left-3 top-3 flex items-center gap-1.5 rounded-full bg-ink/80 px-2.5 py-1 text-2xs font-medium text-paper"><span class="h-1.5 w-1.5 animate-pulse rounded-full bg-run" />Live</span>
					</div>
					<figcaption class="mt-2 truncate text-xs text-muted">{{ live.url }}</figcaption>
				</figure>
				<figure v-else-if="shot" class="mx-auto max-w-4xl">
					<a :href="shot" target="_blank" rel="noopener"><img :src="shot" :alt="`Screenshot at step ${selected}`" class="w-full rounded-md bg-white shadow-pop ring-1 ring-line" /></a>
					<figcaption class="mt-2 text-xs text-muted">Screenshot {{ step?.screenshot ? `after step ${selected}` : 'from an earlier step' }}. Click to open full size.</figcaption>
				</figure>
				<div v-else-if="run.status === 'Passed' && run.steps.length" class="mx-auto max-w-md pt-10 text-sm">
					<p class="font-medium text-ink">{{ run.steps.filter((s) => s.status === 'Passed').length === 1 ? 'The step' : `All ${run.steps.filter((s) => s.status === 'Passed').length} steps` }} passed in {{ ms(run.duration_ms) }}.</p>
					<p v-if="slowest.length" class="mt-4 text-xs font-medium text-muted">Slowest steps</p>
					<ul class="mt-1 divide-y divide-line">
						<li v-for="s in slowest" :key="s.step_no"><button class="flex w-full items-center gap-3 py-2 text-left hover:text-brand" @click="pick(s.step_no)"><span class="w-8 shrink-0 font-mono text-xs text-faint">{{ s.step_no }}</span><span class="min-w-0 flex-1 truncate"><Sentence :step="s" /></span><span class="tnum text-xs text-muted">{{ ms(s.duration_ms) }}</span></button></li>
					</ul>
					<p class="mt-6 text-xs text-muted">No screenshots were kept for this run. Failures are captured automatically; turn on “Screenshot after every step” in the suite settings to keep them all.</p>
				</div>
				<div v-else class="grid h-full place-items-center text-center text-sm text-muted">
					<div><ImageOff class="mx-auto mb-2 h-8 w-8 text-faint" />No screenshot for this step.<br />Failures are captured automatically. Turn on “Screenshot after every step” in the suite settings for more.</div>
				</div>
			</div>
		</div>
	</div>
	<div v-else class="grid h-full place-items-center"><div class="h-6 w-6 animate-spin rounded-full border-2 border-brand/25 border-t-brand" /></div>
</template>
