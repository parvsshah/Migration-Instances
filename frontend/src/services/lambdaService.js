const ENDPOINTS = {
  upload: import.meta.env.VITE_UPLOAD_FUNCTION_URL,
  analysis: import.meta.env.VITE_ANALYSIS_FUNCTION_URL,
  results: import.meta.env.VITE_RESULTS_FUNCTION_URL,
  catalog: import.meta.env.VITE_CATALOG_FUNCTION_URL,
}

const JOB_TOKEN_PREFIX = 'cloud-instance-mapper:job:'

async function postJson(service, payload) {
  const endpoint = ENDPOINTS[service]
  if (!endpoint) {
    const variable = `VITE_${service.toUpperCase()}_FUNCTION_URL`
    throw new Error(`The ${service} endpoint is not configured. Add ${variable} to frontend/.env and restart Vite.`)
  }

  const response = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  let result = {}
  try { result = await response.json() }
  catch { throw new Error('The backend returned an unreadable response.') }
  if (!response.ok) throw new Error(result.error || result.message || `Request failed (${response.status}).`)
  return result
}

function contentTypeFor(file) {
  const extension = file.name.toLowerCase().split('.').pop()
  if (extension === 'csv') return 'text/csv'
  if (extension === 'xlsx') return 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  if (extension === 'json') return 'application/json'
  throw new Error('Unsupported file format. Use CSV, XLSX, or JSON.')
}

function storeJobAccess(jobId, accessToken) {
  if (!jobId || !accessToken) throw new Error('The upload service did not return the required job access details.')
  try { sessionStorage.setItem(`${JOB_TOKEN_PREFIX}${jobId}`, accessToken) }
  catch { throw new Error('This browser cannot store the private job access token. Enable session storage and try again.') }
}

export function getJobAccessToken(jobId) {
  try { return sessionStorage.getItem(`${JOB_TOKEN_PREFIX}${jobId}`) } catch { return null }
}

export async function uploadInventory(file, region, strategy, headroom) {
  if (!(file instanceof File)) throw new Error('Choose an inventory file first.')
  const contentType = contentTypeFor(file)
  const upload = await postJson('upload', {
    file_name: file.name,
    content_type: contentType,
    file_size: file.size,
    region,
    optimization_strategy: strategy,
    headroom,
  })
  const jobId = upload.job_id
  const accessToken = upload.access_token
  storeJobAccess(jobId, accessToken)
  if (!upload.upload_url) throw new Error('The upload service did not return an S3 upload URL.')

  const s3Response = await fetch(upload.upload_url, {
    method: upload.upload_method || 'PUT',
    headers: upload.upload_headers || { 'Content-Type': contentType },
    body: file,
  })
  if (!s3Response.ok) {
    throw new Error(`S3 upload failed (${s3Response.status}). Check the S3 bucket CORS configuration and upload URL.`)
  }
  return { job_id: jobId, access_token: accessToken, status: upload.status || 'awaiting_upload' }
}

export async function runAnalysis(jobId) {
  const accessToken = getJobAccessToken(jobId)
  if (!accessToken) throw new Error('The private access token for this job is missing. Start a new analysis.')
  return postJson('analysis', { job_id: jobId, access_token: accessToken })
}

export async function getResults(jobId) {
  const accessToken = getJobAccessToken(jobId)
  if (!accessToken) throw new Error('This browser session does not have the private token for this job.')
  return postJson('results', { job_id: jobId, access_token: accessToken })
}

export async function getCatalog(region) {
  return postJson('catalog', { region })
}
