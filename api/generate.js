import Anthropic from '@anthropic-ai/sdk';

const client = new Anthropic();
// ANTHROPIC_API_KEY is read automatically from the environment variable

// ── Rate limiter: 3 requests per IP per day ────────────────────────
const WINDOW_MS    = 24 * 60 * 60 * 1000;
const MAX_REQUESTS = 3;
const ipLog        = new Map();

function isRateLimited(ip) {
  const now   = Date.now();
  const entry = ipLog.get(ip) || { count: 0, resetAt: now + WINDOW_MS };
  if (now > entry.resetAt) { entry.count = 0; entry.resetAt = now + WINDOW_MS; }
  entry.count += 1;
  ipLog.set(ip, entry);
  return entry.count > MAX_REQUESTS;
}

// ── Origin check: only accept requests from our own domain ─────────
function isAllowedOrigin(req) {
  const origin  = req.headers['origin']  || '';
  const referer = req.headers['referer'] || '';
  const host    = req.headers['host']    || '';

  // Same-origin browser requests — always allow (no origin header)
  if (!origin && !referer) return true;

  // Allow if origin/referer matches our own host
  const allowed = [host, 'localhost', '127.0.0.1'];
  return allowed.some(h => origin.includes(h) || referer.includes(h));
}

// ── Handler ────────────────────────────────────────────────────────
export default async function handler(req, res) {
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed' });
  }

  // Block cross-origin requests from other sites / scripts
  if (!isAllowedOrigin(req)) {
    return res.status(403).json({ error: 'Forbidden' });
  }

  // Rate limit by IP
  const ip = req.headers['x-forwarded-for']?.split(',')[0]?.trim() || 'unknown';
  if (isRateLimited(ip)) {
    return res.status(429).json({ error: 'You\'ve used your 3 free plans for today — come back tomorrow.' });
  }

  const { prompt } = req.body || {};
  if (!prompt || typeof prompt !== 'string' || prompt.length > 12000) {
    return res.status(400).json({ error: 'Invalid request' });
  }

  try {
    const message = await client.messages.create({
      model: 'claude-haiku-4-5-20251001',
      max_tokens: 1000,
      messages: [{ role: 'user', content: prompt }],
    });

    res.status(200).json({ text: message.content[0]?.text || '' });
  } catch (err) {
    // Log full error server-side only — never expose to browser
    console.error('Claude API error:', err.status, err.message);
    const safeMsg =
      err.status === 401 ? 'Service configuration error — please contact support.' :
      err.status === 429 ? 'Service is busy — please try again in a moment.' :
                           'Something went wrong — please try again.';
    res.status(500).json({ error: safeMsg });
  }
}
