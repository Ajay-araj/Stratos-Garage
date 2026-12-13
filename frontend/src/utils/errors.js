/**
 * Turn any API error into one readable sentence.
 * The backend answers with { message, errors } or { error }, and sometimes with
 * plain field errors such as { email: ['...'] }.
 */
export function getErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (error?.code === 'ERR_NETWORK' || error?.code === 'ECONNABORTED') {
    return 'Cannot reach the server. Please try again in a minute.';
  }
  const data = error?.response?.data;
  if (!data || typeof data !== 'object') return fallback;
  for (const key of ['error', 'message', 'detail']) {
    if (typeof data[key] === 'string') return data[key];
  }
  let first = Object.values(data)[0];
  while (first && typeof first === 'object') first = Object.values(first)[0];
  return typeof first === 'string' ? first : fallback;
}
