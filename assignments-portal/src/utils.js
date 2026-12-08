import markdownit from 'markdown-it'

const md = markdownit();

export function md2html(markdown) {
    return md.render(markdown);
}

// Pilot's nginx refuses requests over 50 MB, so files go up in smaller chunks.
const CHUNK_SIZE = 25 * 1024 * 1024

export async function uploadInChunks(file, url, onProgress) {
  const count = Math.max(1, Math.ceil(file.size / CHUNK_SIZE))
  let uploadedFile
  for (let index = 0; index < count; index++) {
    const offset = index * CHUNK_SIZE
    const form = new FormData()
    form.append('file', file.slice(offset, offset + CHUNK_SIZE), file.name)
    form.append('chunk_index', index)
    form.append('total_chunk_count', count)
    form.append('chunk_byte_offset', offset)
    form.append('total_file_size', file.size)
    // The last chunk saves the file, so a retry after a lost response would fail.
    const attempts = index === count - 1 ? 1 : 3
    uploadedFile = await postWithRetry(url, form, attempts, (loaded) =>
      onProgress(Math.min(offset + loaded, file.size))
    )
  }
  return uploadedFile
}

// The server writes each chunk at its offset, so sending one again is safe.
async function postWithRetry(url, form, attempts, onProgress) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await postForm(url, form, onProgress)
    } catch (error) {
      if (!error.isNetworkError || attempt === attempts) throw error
    }
  }
}

function postForm(url, form, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', url)
    xhr.setRequestHeader('Accept', 'application/json')
    xhr.setRequestHeader('X-Frappe-CSRF-Token', window.csrf_token)
    xhr.upload.onprogress = (e) => onProgress(e.loaded)
    xhr.onerror = () => {
      const error = new Error('Upload failed. Check your connection and try again.')
      error.isNetworkError = true
      reject(error)
    }
    xhr.onload = () => {
      try {
        if (xhr.status !== 200) throw new Error(getServerMessage(xhr.responseText))
        resolve(JSON.parse(xhr.responseText).message)
      } catch (error) {
        reject(error)
      }
    }
    xhr.send(form)
  })
}

function getServerMessage(responseText) {
  try {
    return JSON.parse(JSON.parse(JSON.parse(responseText)._server_messages)[0]).message
  } catch {
    return 'Error Uploading File'
  }
}
