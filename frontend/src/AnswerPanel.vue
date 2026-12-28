<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { Check, CodeXml, Copy, Lightbulb, Table2 } from '@lucide/vue'

const props = defineProps({ answer: { type: Object, required: true } })
const numbers = computed(() => props.answer.columns.map((_, index) => {
  const first = props.answer.rows.find(row => row[index] !== null)
  return typeof first?.[index] === 'number'
}))

const keywords = /^(select|as|from|join|left|inner|on|where|having|group|by|order|desc|asc|limit|offset|and|or|not|exists|is|in|case|when|then|else|end|distinct)$/i
const functions = /^(count|sum|avg|round|min|max|date)$/i
const tokens = computed(() => {
  const parts = props.answer.sql.split(/('(?:[^']|'')*'|"(?:[^"]|"")*"|\b\w+\b)/)
  return parts.map(text => {
    let kind
    if (keywords.test(text)) kind = 'keyword'
    else if (functions.test(text)) kind = 'function'
    else if (text.startsWith("'")) kind = 'string'
    else if (/^\d+$/.test(text)) kind = 'number'
    return { text, kind }
  })
})

const copyState = ref('')
let timer
async function copySql() {
  clearTimeout(timer)
  try {
    await navigator.clipboard.writeText(props.answer.sql)
    copyState.value = 'Copied'
  } catch {
    copyState.value = 'Select the SQL and copy it manually.'
  }
  timer = setTimeout(() => { copyState.value = '' }, 3000)
}
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="answer">
    <section class="panel results" aria-labelledby="results-title">
      <div class="panel-heading">
        <h2 id="results-title"><Table2 />Results</h2>
        <span class="count" role="status">{{ answer.rows.length }} {{ answer.rows.length === 1 ? 'row' : 'rows' }}</span>
      </div>
      <div class="table-scroll" tabindex="0" role="region" aria-label="Query results">
        <table aria-labelledby="results-title">
          <thead><tr>
            <th scope="col" class="index">#</th>
            <th v-for="(name, i) in answer.columns" :key="i" scope="col" :class="{ numeric: numbers[i] }">{{ name }}</th>
          </tr></thead>
          <tbody>
            <tr v-for="(row, index) in answer.rows" :key="index">
              <td class="index">{{ index + 1 }}</td>
              <td v-for="(value, i) in row" :key="i" :class="{ numeric: numbers[i] }">
                <em v-if="value === null">NULL</em><template v-else>{{ value }}</template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="!answer.rows.length" class="empty">No matching rows.</p>
    </section>

    <section class="panel sql" aria-labelledby="sql-title">
      <div class="panel-heading">
        <h2 id="sql-title"><CodeXml />Generated SQL</h2>
        <button class="outline" @click="copySql" aria-live="polite">
          <template v-if="copyState === 'Copied'"><Check />Copied</template>
          <template v-else><Copy />Copy SQL</template>
        </button>
      </div>
      <p v-if="copyState && copyState !== 'Copied'" role="status">{{ copyState }}</p>
      <pre tabindex="0"><code><span v-for="(part, i) in tokens" :key="i" :class="part.kind">{{ part.text }}</span></code></pre>
      <div class="explanation">
        <h3><Lightbulb />Query explanation</h3>
        <p>{{ answer.explanation }}</p>
      </div>
    </section>
  </div>
</template>
