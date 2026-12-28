<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import {
  ArrowRight, ArrowUpRight, Boxes, ChevronRight, CircleAlert, Database,
  List, LoaderCircle, ReceiptText, Search, ShieldAlert, ShieldCheck, Truck,
  Wallet, X,
} from '@lucide/vue'
import { ask, getExamples, getSchema } from './api.js'
import AnswerPanel from './AnswerPanel.vue'

const examples = ref(null)
const examplesError = ref('')
const question = ref('')
const input = ref(null)
const running = ref(false)
const answer = ref(null)
const error = ref(null)
const dialog = ref(null)
const section = ref('examples')
const filter = ref('')
const schema = ref(null)
const schemaError = ref('')
const schemaLoading = ref(false)
const mode = computed(() => answer.value?.mode ?? examples.value?.mode)
const tooLong = computed(() => [...question.value.trim()].length > 500)
const canRun = computed(() => examples.value && !running.value && question.value.trim() && !tooLong.value)
const filtered = computed(() => examples.value?.questions.filter(
  q => q.toLowerCase().includes(filter.value.toLowerCase().trim()),
))
const blocked = computed(() => error.value?.code === 'query_rejected')
const unknown = computed(() => error.value?.code === 'demo_question_unknown')

async function loadExamples() {
  examplesError.value = ''
  try {
    examples.value = await getExamples()
  } catch (err) {
    examplesError.value = err.message
  }
}

async function loadSchema() {
  if (schemaLoading.value) return
  schemaError.value = ''
  schemaLoading.value = true
  try {
    schema.value = await getSchema()
  } catch (err) {
    schemaError.value = err.message
  } finally {
    schemaLoading.value = false
  }
}

async function showDialog(name) {
  section.value = name
  filter.value = ''
  if (name === 'schema' && !schema.value) loadSchema()
  await nextTick()
  dialog.value.showModal()
}

function resetResult() {
  answer.value = null
  error.value = null
}

function selectQuestion(text) {
  if (running.value) return
  dialog.value.close()
  question.value = text
  resetResult()
  input.value.focus()
  input.value.scrollIntoView({ block: 'nearest' })
}

function onEnter(event) {
  if (event.isComposing) return
  event.preventDefault()
  run()
}

async function run() {
  if (!canRun.value) return
  resetResult()
  running.value = true
  try {
    answer.value = await ask(question.value.trim())
  } catch (err) {
    error.value = err
  } finally {
    running.value = false
  }
}

function testGuardrail() {
  if (running.value) return
  question.value = examples.value.guardrail_example
  run()
}

function topicIcon(text) {
  if (/paid|pay |amount/i.test(text)) return Wallet
  if (/purchase orders/i.test(text)) return Truck
  if (/product|SKU/i.test(text)) return Boxes
  return ReceiptText
}

onMounted(loadExamples)
</script>

<template>
  <header class="masthead">
    <div class="wrap mast-row">
      <div class="brand"><img src="/ledger.svg" width="34" height="34" alt="" />AskLedger</div>
      <div class="tools">
        <span v-if="mode" class="mode" :class="mode">
          {{ mode === 'demo' ? 'Demo mode' : 'Model mode' }}
        </span>
        <button class="outline" @click="showDialog('schema')" aria-label="View schema">
          <Database /><span>View schema</span>
        </button>
      </div>
    </div>
  </header>

  <main class="wrap">
    <form class="composer" @submit.prevent="run">
      <svg v-once class="engraving" viewBox="0 0 800 240" preserveAspectRatio="none" aria-hidden="true">
        <path v-for="n in 45" :key="n"
          :d="`M0 ${105 + n * 3} C235 ${185 - n * 4} 305 ${-185 + n * 8} 528 ${38 + n * 4} S760 ${120 - n * 3} 880 ${-130 + n * 5}`" />
      </svg>
      <div class="composer-title">
        <h1><label for="question">Ask a question</label></h1>
        <span><ShieldCheck />Read-only</span>
      </div>
      <div class="question-box">
        <Search />
        <textarea id="question" v-model="question" rows="1" required
          :readonly="running" :aria-invalid="tooLong" aria-describedby="hint"
          placeholder="Ask about invoices, orders or inventory…"
          @input="resetResult"
          @keydown.enter.exact="onEnter"
          ref="input"></textarea>
        <button class="primary" :disabled="!canRun">
          {{ running ? 'Running' : 'Run query' }}<LoaderCircle v-if="running" class="spin" /><ArrowRight v-else />
        </button>
      </div>
      <div class="form-actions">
        <button type="button" class="examples" :disabled="!examples || running" @click="showDialog('examples')">
          <List />Examples <span v-if="examples">{{ examples.questions.length }}</span>
        </button>
        <span id="hint" :class="{ warning: tooLong }" :role="tooLong ? 'alert' : undefined">
          <template v-if="tooLong">Use 500 characters or fewer.</template>
          <template v-else-if="mode === 'demo'">Choose a listed question in demo mode.</template>
          <template v-else-if="examples">Ask about the synthetic dataset.</template>
        </span>
        <button v-if="mode === 'demo' && examples.guardrail_example" type="button"
          class="guard" :disabled="running" @click="testGuardrail">
          <ShieldAlert />Test guardrail
        </button>
      </div>
    </form>

    <div v-if="examplesError" class="notice" role="alert">
      <CircleAlert /><div><h2>Examples unavailable</h2><p>{{ examplesError }}</p>
      <button class="outline" @click="loadExamples">Retry</button></div>
    </div>
    <div v-else-if="!examples || running" class="progress" role="status">
      <LoaderCircle class="spin" />{{ running ? 'Running your query…' : 'Loading examples…' }}
    </div>
    <div v-else-if="error" class="notice" :class="{ blocked }" role="alert">
      <ShieldAlert v-if="blocked" /><CircleAlert v-else />
      <div>
        <h2 v-if="blocked">Query blocked by guardrail</h2>
        <h2 v-else-if="unknown">Question outside the demo</h2>
        <h2 v-else>Could not complete the query</h2>
        <p>{{ error.message }}</p>
        <button v-if="blocked || unknown" class="outline" @click="showDialog('examples')">
          Browse examples <ArrowRight />
        </button>
        <button v-else class="outline" @click="run">Try again</button>
      </div>
    </div>
    <AnswerPanel v-else-if="answer" :answer="answer" />
    <section v-if="examples && !answer && !running" class="starters" aria-labelledby="starters-title">
      <div class="section-heading">
        <h2 id="starters-title">Example questions</h2>
        <button class="link" @click="showDialog('examples')">View all <ArrowRight /></button>
      </div>
      <div class="suggestions">
        <button v-for="text in examples.questions.slice(0, 6)" :key="text" @click="selectQuestion(text)">
          <span><component :is="topicIcon(text)" /></span>{{ text }}<ArrowUpRight />
        </button>
      </div>
    </section>
    <footer><Database />Synthetic data<span v-if="answer">· &nbsp;As of {{ answer.as_of }}</span></footer>
  </main>

  <dialog ref="dialog" aria-labelledby="dialog-title" @click.self="dialog.close()">
    <div class="dialog-inner">
      <div class="section-heading">
        <h2 id="dialog-title">{{ section === 'examples' ? 'Example questions' : 'Dataset schema' }}</h2>
        <button class="close" aria-label="Close" @click="dialog.close()"><X /></button>
      </div>
      <template v-if="section === 'examples'">
        <input type="search" aria-label="Search examples" placeholder="Search examples" v-model="filter" autofocus />
        <div class="choices">
          <button v-for="text in filtered" :key="text" @click="selectQuestion(text)">{{ text }}<ChevronRight /></button>
          <p v-if="!filtered?.length" role="status">No matching examples.</p>
        </div>
      </template>
      <div v-else-if="schemaError" role="alert">
        <p>{{ schemaError }}</p><button class="outline" @click="loadSchema">Retry</button>
      </div>
      <template v-else-if="schema">
        <p>Synthetic data as of {{ schema.as_of }}</p>
        <div class="choices">
          <details v-for="(fields, table) in schema.tables" :key="table">
            <summary>{{ table }}</summary>
            <dl><div v-for="(type, field) in fields" :key="field"><dt>{{ field }}</dt><dd>{{ type }}</dd></div></dl>
          </details>
        </div>
      </template>
      <p v-else role="status">Loading schema…</p>
    </div>
  </dialog>
</template>
