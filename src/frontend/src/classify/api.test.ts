import { describe, expect, it } from 'vitest'
import { fileIssue, parsePrediction } from './api'
import animals from './animals.json'
import manifest from '../../../model/bundles/deep160-v1/manifest.json'

const valid = { index: 1, key: 'cavallo', label: 'horse', score: 0.75, scores: [0.25, 0.75, 0, 0, 0, 0, 0, 0, 0, 0] }

describe('classifier contract', () => {
  it('matches every key, English label and position in the approved manifest', () => {
    expect(animals.map(({ key, label }, index) => ({ index, key, label }))).toEqual(manifest.classes)
    expect(parsePrediction(valid)).toEqual(valid)
  })
  it.each([
    null, 'dog', {}, { ...valid, index: 0 }, { ...valid, label: 'dog' }, { ...valid, key: 'cane' },
    { ...valid, score: 0.8 }, { ...valid, scores: [0.25, 0.75] },
    { ...valid, scores: [0.15, ...valid.scores.slice(1)] },
    { ...valid, scores: [NaN, ...valid.scores.slice(1)] },
    { ...valid, scores: ['0.25', ...valid.scores.slice(1)] },
    { ...valid, scores: [0.5, 0.5, ...valid.scores.slice(2)], score: 0.5 },
  ])('rejects a malformed prediction %#', (value) => {
    expect(() => parsePrediction(value)).toThrow('unexpected response')
  })
})

it('validates single-file format and the exact binary size boundary', () => {
  const limit = 8 * 1024 * 1024
  expect(fileIssue(new File([], 'empty.jpg', { type: 'image/jpeg' }))).toContain('empty')
  expect(fileIssue(new File(['x'], 'post.gif', { type: 'image/gif' }))).toContain('JPG')
  expect(fileIssue(new File(['x'], 'a.JPEG'))).toBeUndefined()
  expect(fileIssue(new File([new ArrayBuffer(limit)], 'x.png', { type: 'image/png' }))).toBeUndefined()
  expect(fileIssue(new File([new ArrayBuffer(limit + 1)], 'x.png', { type: 'image/png' }))).toContain('8 MB')
})
