export const API_BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
export const MAX_UPLOAD_BYTES = 20 * 1024 * 1024
export const MAX_IMAGE_PIXELS = 12_000_000
export const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/jpg', 'image/png'])
export const ACCEPTED_IMAGE_TYPES = Array.from(ALLOWED_IMAGE_TYPES).join(',')

export function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${Math.round((bytes / (1024 * 1024)) * 10) / 10} MB`
}

function formatMegapixels(pixels) {
  return `${Math.round((pixels / 1_000_000) * 10) / 10} MP`
}

async function readImageDimensions(file) {
  if (typeof Image === 'undefined' || typeof URL === 'undefined') return null

  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file)
    const img = new Image()

    const cleanup = () => URL.revokeObjectURL(url)

    img.onload = () => {
      cleanup()
      resolve({ width: img.naturalWidth, height: img.naturalHeight })
    }
    img.onerror = () => {
      cleanup()
      reject(new Error('Could not read this image. Try another JPG or PNG file.'))
    }
    img.src = url
  })
}

export async function validateImageFile(file, { checkPixels = true } = {}) {
  if (!file) return 'Choose a JPG or PNG image.'
  if (!ALLOWED_IMAGE_TYPES.has(file.type)) return 'Please upload a JPG or PNG image.'
  if (file.size <= 0) return 'The selected image is empty.'
  if (file.size > MAX_UPLOAD_BYTES) {
    return `Images must be ${formatBytes(MAX_UPLOAD_BYTES)} or smaller.`
  }

  if (checkPixels) {
    let dimensions
    try {
      dimensions = await readImageDimensions(file)
    } catch (e) {
      return e.message ?? 'Could not read this image. Try another JPG or PNG file.'
    }

    if (dimensions) {
      const pixels = dimensions.width * dimensions.height
      if (pixels > MAX_IMAGE_PIXELS) {
        return `Images must be ${formatMegapixels(MAX_IMAGE_PIXELS)} or smaller. This image is ${formatMegapixels(pixels)}.`
      }
    }
  }

  return ''
}

async function assertValidImageFile(file) {
  const error = await validateImageFile(file)
  if (error) throw new Error(error)
}

async function readErrorMessage(res, fallback) {
  const text = await res.text().catch(() => '')
  if (!text) return fallback

  try {
    const data = JSON.parse(text)
    if (typeof data.detail === 'string') return data.detail
    if (Array.isArray(data.detail)) {
      return data.detail
        .map(item => item.msg ?? item.message ?? item.detail)
        .filter(Boolean)
        .join(' ')
    }
    if (typeof data.message === 'string') return data.message
    if (typeof data.error === 'string') return data.error
  } catch {
    return text
  }

  return fallback
}

async function requestJson(path, options, fallback) {
  const res = await fetch(`${API_BASE_URL}${path}`, options)
  if (!res.ok) throw new Error(await readErrorMessage(res, fallback))
  return res.json()
}

async function requestBlob(path, options, fallback) {
  const res = await fetch(`${API_BASE_URL}${path}`, options)
  if (!res.ok) throw new Error(await readErrorMessage(res, fallback))
  return res.blob()
}

function appendAnalysisOptions(fd, opts = {}) {
  fd.append('conf', opts.conf ?? 0.40)
  fd.append('iou', opts.iou ?? 0.45)
  fd.append('skin_type', opts.skinType ?? 'oily')
}

export async function analyzeImage(file, opts = {}) {
  await assertValidImageFile(file)

  const fd = new FormData()
  fd.append('image', file)
  appendAnalysisOptions(fd, opts)
  fd.append('show_masks', opts.showMasks ?? true)

  return requestJson('/analyze', { method: 'POST', body: fd }, 'Analysis failed.')
}

export async function downloadReport(file, opts = {}) {
  await assertValidImageFile(file)

  const fd = new FormData()
  fd.append('image', file)
  appendAnalysisOptions(fd, opts)
  fd.append('patient_name', opts.patientName ?? 'Anonymous')

  return requestBlob('/report', { method: 'POST', body: fd }, 'Report generation failed.')
}

export async function extractIngredients(file) {
  await assertValidImageFile(file)

  const fd = new FormData()
  fd.append('label_image', file)
  return requestJson(
    '/ingredients/extract',
    { method: 'POST', body: fd },
    'Ingredient extraction failed.'
  )
}

export function parseIngredientText(value) {
  return String(value ?? '')
    .split(',')
    .map(item => item.trim().toLowerCase())
    .filter(Boolean)
}

export async function analyseIngredients(ingredients) {
  const cleaned = (Array.isArray(ingredients) ? ingredients : [])
    .map(item => String(item).trim().toLowerCase())
    .filter(Boolean)

  if (!cleaned.length) throw new Error('Enter at least one ingredient to analyse.')

  const fd = new FormData()
  fd.append('ingredients', JSON.stringify(cleaned))
  return requestJson(
    '/ingredients/analyse',
    { method: 'POST', body: fd },
    'Ingredient analysis failed.'
  )
}

export async function healthCheck() {
  return requestJson('/health', undefined, 'Health check failed.')
}
