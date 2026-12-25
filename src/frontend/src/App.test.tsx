import '@testing-library/jest-dom/vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import App from './App'

const fetchMock = vi.fn<typeof fetch>()
const revoke = vi.fn()
const dog = { index: 0, label: 'dog', key: 'cane', score: 0.8, scores: [0.8, 0.2, 0, 0, 0, 0, 0, 0, 0, 0] }
const photo = (name = 'private.jpg') => new File(['pixels'], name, { type: 'image/jpeg' })
const upload = () => screen.getByLabelText('Animal photo')
const button = (name: string) => screen.getByRole('button', { name })

beforeEach(() => {
  fetchMock.mockReset()
  revoke.mockClear()
  vi.stubGlobal('fetch', fetchMock)
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL = vi.fn().mockReturnValueOnce('blob:first').mockReturnValue('blob:next')
    static revokeObjectURL = revoke
  })
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('offers a keyboard-accessible photo chooser and all ten examples', () => {
  render(<App />)
  expect(button('Choose photo')).toBeEnabled()
  expect(screen.getAllByRole('button', { name: /^Classify example/ })).toHaveLength(10)
})

it('previews locally, preserves a cancelled selection and posts one anonymized image on submit', async () => {
  const user = userEvent.setup()
  render(<App />)
  fetchMock.mockResolvedValueOnce(Response.json(dog))
  await user.upload(upload(), photo())
  fireEvent.change(upload(), { target: { files: [] } })
  expect(screen.getByAltText('Preview of private.jpg')).toHaveAttribute('src', 'blob:first')
  expect(fetchMock).not.toHaveBeenCalled()
  await waitFor(() => expect(button('Classify photo')).toHaveFocus())
  await user.keyboard('{Enter}')
  const [url, options] = fetchMock.mock.calls[0]
  expect(url).toBe('/api/classify')
  expect(options?.method).toBe('POST')
  expect(options?.headers).toBeUndefined()
  expect(options?.body).toBeInstanceOf(FormData)
  if (!(options?.body instanceof FormData)) throw new Error('Expected multipart body')
  expect(options.body.getAll('image')).toHaveLength(1)
  expect(options.body.get('image')).toMatchObject({ name: 'photo', type: 'image/jpeg' })
  expect(await screen.findByRole('heading', { name: /dog/i })).toBeVisible()
  expect(screen.getAllByRole('listitem')).toHaveLength(3)
  await user.click(button('View all 10 scores'))
  expect(screen.getAllByRole('listitem')).toHaveLength(10)
  await user.click(button('Start over'))
  expect(revoke).toHaveBeenCalledWith('blob:first')
  expect(screen.queryByText('Classification result')).toBeNull()
})

it('aborts on replacement and discards a late response even if the transport ignores cancellation', async () => {
  const user = userEvent.setup()
  const pending = Promise.withResolvers<Response>()
  fetchMock.mockReturnValueOnce(pending.promise)
  render(<App />)
  await user.upload(upload(), photo())
  await user.click(button('Classify photo'))
  expect(screen.getByRole('status')).toHaveTextContent('Classifying')
  expect(screen.queryByRole('button', { name: 'Classify photo' })).toBeNull()
  await user.upload(upload(), photo('next.jpg'))
  expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true)
  expect(revoke).toHaveBeenCalledWith('blob:first')
  await act(async () => pending.resolve(Response.json(dog)))
  expect(screen.queryByText('Classification result')).toBeNull()
  expect(screen.getByAltText('Preview of next.jpg')).toBeVisible()
})

it('handles multi-file drops, an unreadable image and a new valid drop without posting', () => {
  const { unmount } = render(<App />)
  const target = screen.getByRole('region', { name: 'Upload a photo' })
  fireEvent.drop(target, { dataTransfer: { files: [photo(), photo()] } })
  expect(screen.getByRole('alert')).toHaveTextContent('one photo')
  fireEvent.drop(target, { dataTransfer: { files: [photo()] } })
  fireEvent.error(screen.getByAltText('Preview of private.jpg'))
  expect(screen.getByRole('alert')).toHaveTextContent('Cannot preview')
  fireEvent.drop(target, { dataTransfer: { files: [photo('valid.jpg')] } })
  expect(screen.queryByRole('alert')).toBeNull()
  expect(button('Classify photo')).toBeEnabled()
  unmount()
  expect(revoke).toHaveBeenCalledTimes(2)
  expect(fetchMock).not.toHaveBeenCalled()
})

it('retains the file for retry after transport, API and invalid JSON errors', async () => {
  const user = userEvent.setup()
  render(<App />)
  fetchMock.mockRejectedValueOnce(new TypeError('offline'))
    .mockResolvedValueOnce(new Response(null, { status: 429 }))
    .mockResolvedValueOnce(new Response('<html>'))
    .mockResolvedValueOnce(Response.json(dog))
  await user.upload(upload(), photo())
  await user.click(button('Classify photo'))
  expect(screen.getByRole('alert')).toHaveTextContent('connection')
  await user.click(button('Try again'))
  expect(screen.getByRole('alert')).toHaveTextContent('busy')
  await user.click(button('Try again'))
  expect(screen.getByRole('alert')).toHaveTextContent('unexpected')
  await user.click(button('Try again'))
  expect(screen.getByText('Classification result')).toBeVisible()
  expect(screen.queryByRole('alert')).toBeNull()
})

it('cancels a sample download before it can submit and handles unavailable examples', async () => {
  const user = userEvent.setup()
  const pending = Promise.withResolvers<Response>()
  fetchMock.mockReturnValueOnce(pending.promise).mockResolvedValueOnce(new Response(null, { status: 404 }))
  render(<App />)
  await user.click(button('Classify example: dog'))
  await user.click(button('Cancel'))
  await act(async () => pending.resolve(new Response('photo')))
  expect(fetchMock).toHaveBeenCalledTimes(1)
  await user.click(button('Classify example: horse'))
  expect(screen.getByRole('alert')).toHaveTextContent('Could not load')
})
