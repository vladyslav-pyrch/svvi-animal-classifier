import animals from './animals.json'

/** One verified reply in the deep160-v1 output order, with a softmax score for every class. */
export type Prediction = {
  index: number
  key: string
  label: string
  score: number
  scores: number[]
}

const invalidReply = 'The classifier returned an unexpected response. Please try again.'

/** Reject a stale class map, invalid distribution, or winner unrelated to the scores. */
export function parsePrediction(value: unknown): Prediction {
  if (
    !value || typeof value !== 'object' ||
    !('index' in value) || typeof value.index !== 'number' ||
    !('key' in value) || !('label' in value) || !('score' in value) ||
    !('scores' in value) || !Array.isArray(value.scores)
  ) {
    throw new Error(invalidReply)
  }
  const scores: unknown[] = value.scores
  const animal = animals[value.index]
  if (
    !animal || value.key !== animal.key || value.label !== animal.label ||
    scores.length !== animals.length ||
    !scores.every((n): n is number => typeof n === 'number' && n >= 0 && n <= 1) ||
    Math.abs(scores.reduce((sum, n) => sum + n, 0) - 1) > 1e-5 ||
    value.score !== scores[value.index] || value.index !== scores.indexOf(Math.max(...scores))
  ) {
    throw new Error(invalidReply)
  }
  return { key: animal.key, label: animal.label, index: value.index, score: scores[value.index], scores }
}

/** Fast chooser feedback only. ASP.NET checks the encoded bytes and decoded dimensions. */
export function fileIssue(file: File): string | undefined {
  if (!file.size) return 'That file is empty. Choose another photo.'
  if (file.size > 8 * 1024 * 1024) return 'Choose a photo no larger than 8 MB.'
  if (!['image/jpeg', 'image/png'].includes(file.type) &&
      !(file.type === '' && /\.(jpe?g|png)$/i.test(file.name))) {
    return 'Choose a JPG or PNG photo.'
  }
}

const errors: Record<number, string> = {
  400: 'This image could not be read. Choose another photo.',
  413: 'The image is too large. Reduce its size or dimensions and try again.',
  415: 'The classifier could not read this file. Choose a valid JPG or PNG.',
  429: 'The classifier is busy. Wait a moment and try again.',
}

/** The browser owns the multipart boundary. Never send the original local filename. */
export async function classify(file: File, signal: AbortSignal): Promise<Prediction> {
  const form = new FormData()
  form.append('image', file, 'photo')
  let response: Response
  try {
    response = await fetch('/api/classify', { method: 'POST', body: form, signal })
  } catch {
    throw new Error('Cannot reach the classifier. Check your connection and try again.')
  }
  if (!response.ok) {
    throw new Error(errors[response.status] ?? 'The classifier is unavailable. Please try again.')
  }
  const reply: unknown = await response.json().catch(() => null)
  return parsePrediction(reply)
}

export function sampleUrl(label: string) {
  return `/examples/${label}.jpg`
}

/** Examples use the same upload path as local files, with no prediction baked into the UI. */
export async function loadSample(label: string, signal: AbortSignal) {
  const response = await fetch(sampleUrl(label), { signal })
  if (!response.ok) throw new Error('Example unavailable')
  return new File([await response.blob()], `${label}.jpg`, { type: 'image/jpeg' })
}
