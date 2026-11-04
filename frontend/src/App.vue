<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { createJob, downloadUrl, getHealth, getJob } from './api'

const file = ref(null)
const validate = ref(true)
const busy = ref(false)
const job = ref(null)
const jobId = ref(null)
const pageError = ref('')
const apiOnline = ref(false)
const restored = ref(false)
const dragging = ref(false)
let pollTimer = null

const isActive = computed(() => job.value && ['queued', 'running'].includes(job.value.status))
const isTerminal = computed(() => job.value && ['completed', 'failed'].includes(job.value.status))
const progressPercent = computed(() => {
  if (job.value?.status === 'completed') return 100
  if (!job.value || !job.value.total_chunks) return 0
  return Math.min(100, Math.round((job.value.completed_chunks / job.value.total_chunks) * 100))
})
const phaseLabel = computed(() => {
  const phases = {
    queued: 'В очереди',
    preparing: 'Подготовка книги',
    recovering: 'Восстановление после перезапуска',
    translating: 'Перевод',
    validating: 'Проверка перевода',
    packaging: 'Сборка EPUB',
    completed: 'Готово',
    failed: 'Не удалось завершить',
  }
  return phases[job.value?.phase] || 'Подготовка книги'
})
const etaConfidenceLabel = computed(() => {
  const confidence = job.value?.eta_confidence
  if (confidence === 'high') return 'уточнённая оценка'
  if (confidence === 'medium') return 'оценка по текущей скорости'
  return 'предварительная оценка'
})
const downloadHref = computed(() => {
  const path = job.value?.download_url
  return path ? downloadUrl(path) : ''
})

function formatDuration(value) {
  if (value == null) return 'уточняется'
  const seconds = Math.max(0, Math.round(value))
  if (seconds < 60) return `${seconds} сек.`
  const minutes = Math.floor(seconds / 60)
  const remainder = seconds % 60
  if (minutes < 60) return remainder ? `${minutes} мин. ${remainder} сек.` : `${minutes} мин.`
  const hours = Math.floor(minutes / 60)
  const leftMinutes = minutes % 60
  return leftMinutes ? `${hours} ч. ${leftMinutes} мин.` : `${hours} ч.`
}

function formatBytes(value) {
  if (value < 1024 * 1024) return `${Math.max(1, Math.round(value / 1024))} КБ`
  return `${(value / (1024 * 1024)).toFixed(1)} МБ`
}

function clearPoll() {
  if (pollTimer) window.clearTimeout(pollTimer)
  pollTimer = null
}

function clearCurrentJob() {
  clearPoll()
  localStorage.removeItem('active_job_id')
  job.value = null
  jobId.value = null
  restored.value = false
  pageError.value = ''
}

function schedulePoll(id, delay = 2000) {
  clearPoll()
  pollTimer = window.setTimeout(() => pollStatus(id), delay)
}

async function pollStatus(id) {
  try {
    const current = await getJob(id)
    job.value = current
    jobId.value = id
    pageError.value = ''
    if (['completed', 'failed'].includes(current.status)) {
      localStorage.removeItem('active_job_id')
      clearPoll()
      return
    }
    schedulePoll(id)
  } catch (error) {
    if (error.status === 404 || error.status === 422) {
      localStorage.removeItem('active_job_id')
      job.value = null
      jobId.value = null
      pageError.value = 'Не удалось восстановить задачу. Загрузите EPUB ещё раз.'
      clearPoll()
      return
    }
    pageError.value = 'Нет связи с API. Повторно проверю состояние задачи через несколько секунд.'
    schedulePoll(id, 5000)
  }
}

async function submitJob() {
  if (!file.value || busy.value) return
  busy.value = true
  pageError.value = ''
  try {
    const accepted = await createJob(file.value, validate.value)
    jobId.value = accepted.job_id
    localStorage.setItem('active_job_id', accepted.job_id)
    job.value = {
      ...accepted,
      original_filename: file.value.name,
      completed_files: 0,
      completed_chunks: 0,
      elapsed_seconds: 0,
      eta_seconds: accepted.eta_seconds,
      phase: 'queued',
      validate: validate.value,
    }
    restored.value = false
    await pollStatus(accepted.job_id)
  } catch (error) {
    pageError.value = error.message
  } finally {
    busy.value = false
  }
}

function chooseFile(candidate) {
  if (!candidate) return
  if (!candidate.name.toLowerCase().endsWith('.epub')) {
    pageError.value = 'Поддерживаются только файлы EPUB.'
    return
  }
  file.value = candidate
  pageError.value = ''
}

function onFileChange(event) {
  chooseFile(event.target.files?.[0])
  event.target.value = ''
}

function onDrop(event) {
  dragging.value = false
  chooseFile(event.dataTransfer?.files?.[0])
}

async function checkApi() {
  try {
    await getHealth()
    apiOnline.value = true
  } catch {
    apiOnline.value = false
  }
}

onMounted(async () => {
  await checkApi()
  const savedJobId = localStorage.getItem('active_job_id')
  if (savedJobId) {
    restored.value = true
    jobId.value = savedJobId
    await pollStatus(savedJobId)
  }
})

onUnmounted(clearPoll)
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <a class="brand" href="#top" aria-label="Bookwise — главная">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none">
            <path d="M7 6.5h12.5A5.5 5.5 0 0 1 25 12v13H12.5A5.5 5.5 0 0 0 7 30V6.5Z" transform="translate(0 -3)" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round" />
            <path d="M10 11h7M10 15h6M10 19h5" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
          </svg>
        </span>
        <span>bookwise</span>
      </a>
      <div class="api-state" :class="{ online: apiOnline }" aria-live="polite">
        <span class="api-dot"></span>
        {{ apiOnline ? 'Сервер доступен' : 'Проверяем сервер' }}
      </div>
    </header>

    <main id="top" class="main-content">
      <section class="intro">
        <div class="eyebrow"><span class="eyebrow-line"></span> Умный перевод книг</div>
        <h1>Ваша книга.<br /><span>Новый язык.</span></h1>
        <p class="intro-copy">Загрузите EPUB — мы переведём главы, сохраним структуру и соберём книгу обратно.</p>
      </section>

      <section v-if="!isActive && !isTerminal" class="workspace-card" aria-labelledby="upload-title">
        <div class="card-heading">
          <div>
            <div class="step-label">ШАГ 1 ИЗ 2</div>
            <h2 id="upload-title">Добавьте книгу</h2>
          </div>
          <span class="format-badge">EPUB</span>
        </div>

        <label
          class="dropzone"
          :class="{ dragging }"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
        >
          <input class="visually-hidden" type="file" accept=".epub,application/epub+zip" @change="onFileChange" />
          <template v-if="file">
            <span class="file-icon selected" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><path d="M6 3.75h8l4 4v12.5H6V3.75Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M14 3.75v4h4M9 12h6M9 15.5h6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
            </span>
            <span class="drop-title file-name">{{ file.name }}</span>
            <span class="drop-hint">{{ formatBytes(file.size) }} · нажмите, чтобы заменить</span>
          </template>
          <template v-else>
            <span class="file-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5M5 14v4.25A1.75 1.75 0 0 0 6.75 20h10.5A1.75 1.75 0 0 0 19 18.25V14" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </span>
            <span class="drop-title">Перетащите EPUB сюда</span>
            <span class="drop-hint">или <span class="browse-link">выберите файл</span> на устройстве</span>
          </template>
        </label>

        <div class="settings-row">
          <div class="setting-copy">
            <span class="setting-title">Проверить перевод</span>
            <span class="setting-description">Дополнительный проход для качества и точности</span>
          </div>
          <label class="switch" aria-label="Перевести и проверить результат">
            <input v-model="validate" type="checkbox" />
            <span class="switch-track"></span>
          </label>
        </div>

        <div class="estimate-note">
          <span class="clock-icon" aria-hidden="true">◷</span>
          <span>Покажем примерное время до запуска и уточним его по ходу перевода.</span>
        </div>

        <button class="primary-button" type="button" :disabled="!file || busy" @click="submitJob">
          <span v-if="busy" class="spinner"></span>
          {{ busy ? 'Загружаем книгу…' : 'Начать перевод' }}
          <svg v-if="!busy" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M4 10h11m-4-4 4 4-4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </button>
        <p class="privacy-note"><span aria-hidden="true">⌑</span> EPUB обрабатывается локально в вашем серверном стеке</p>
        <p v-if="pageError" class="error-message" role="alert">{{ pageError }}</p>
      </section>

      <section v-else class="workspace-card job-card" aria-live="polite">
        <div class="card-heading">
          <div>
            <div class="step-label">ШАГ 2 ИЗ 2 <span v-if="restored" class="restored-pill">ВОССТАНОВЛЕНО</span></div>
            <h2>{{ job?.status === 'completed' ? 'Книга готова' : job?.status === 'failed' ? 'Нужна повторная попытка' : 'Переводим книгу' }}</h2>
          </div>
          <span class="status-badge" :class="job?.status">{{ job?.status === 'completed' ? 'Готово' : job?.status === 'failed' ? 'Ошибка' : 'В работе' }}</span>
        </div>

        <div class="job-file-row">
          <span class="file-icon compact" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none"><path d="M6 3.75h8l4 4v12.5H6V3.75Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M14 3.75v4h4" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>
          </span>
          <div class="job-file-copy">
            <strong>{{ job?.original_filename || 'Загруженная книга' }}</strong>
            <span>{{ job?.validate ? 'Перевод с проверкой' : 'Перевод без проверки' }}</span>
          </div>
        </div>

        <div class="progress-section">
          <div class="progress-labels">
            <span>{{ phaseLabel }}</span>
            <strong>{{ progressPercent }}%</strong>
          </div>
          <div class="progress-track" role="progressbar" :aria-valuenow="progressPercent" aria-valuemin="0" aria-valuemax="100" :aria-label="`Готово ${progressPercent}%`">
            <span class="progress-value" :style="{ width: `${progressPercent}%` }"></span>
          </div>
          <div class="progress-meta">
            <span>{{ job?.completed_chunks || 0 }} из {{ job?.total_chunks || 0 }} блоков</span>
            <span>{{ job?.completed_files || 0 }} из {{ job?.total_files || 0 }} файлов</span>
          </div>
        </div>

        <div class="metrics-grid">
          <div class="metric">
            <span class="metric-label">Прошло</span>
            <strong>{{ formatDuration(job?.elapsed_seconds || 0) }}</strong>
          </div>
          <div class="metric">
            <span class="metric-label">Осталось примерно</span>
            <strong>{{ job?.status === 'completed' ? '0 сек.' : formatDuration(job?.eta_seconds) }}</strong>
            <small v-if="isActive">{{ etaConfidenceLabel }}</small>
          </div>
        </div>

        <p v-if="job?.current_file && isActive" class="current-file">Сейчас: {{ job.current_file.split('/').pop() }}</p>
        <p v-if="pageError" class="error-message" role="status">{{ pageError }}</p>
        <p v-if="job?.error" class="error-message" role="alert">{{ job.error }}</p>

        <a v-if="job?.status === 'completed' && downloadHref" class="primary-button download-button" :href="downloadHref">
          Скачать переведённый EPUB
          <svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M10 3v9m0 0 3.5-3.5M10 12 6.5 8.5M4 14v2.25A1.75 1.75 0 0 0 5.75 18h8.5A1.75 1.75 0 0 0 16 16.25V14" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </a>
        <button v-if="isTerminal" class="secondary-button" type="button" @click="clearCurrentJob">Перевести другую книгу</button>
        <p v-if="isActive" class="resume-note">Можно закрыть страницу — задача продолжится, а прогресс восстановится при следующем входе.</p>
      </section>

      <div class="feature-strip">
        <div class="feature-item"><span class="feature-icon purple">01</span><span><strong>Структура сохранится</strong><small>Главы, иллюстрации и оформление EPUB</small></span></div>
        <div class="feature-item"><span class="feature-icon mint">02</span><span><strong>Прогресс всегда под рукой</strong><small>Состояние задачи хранится надёжно</small></span></div>
        <div class="feature-item"><span class="feature-icon amber">03</span><span><strong>Файл остаётся вашим</strong><small>Работа идёт в вашем локальном стеке</small></span></div>
      </div>
    </main>

    <footer class="footer"><span>bookwise</span><span>Перевод книг, бережно к оригиналу.</span></footer>
  </div>
</template>
