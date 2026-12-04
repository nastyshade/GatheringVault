const API_URL = process.env.API_URL ?? "http://api:8000";

type Context = { params: Promise<{ path: string[] }> };

async function forward(request: Request, context: Context) {
  const { path } = await context.params;
  const incoming = new URL(request.url);
  const target = new URL(path.join("/") + incoming.search, API_URL + "/");

  const headers = new Headers();
  for (const name of ["accept", "content-type", "cookie"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  const response = await fetch(target, {
    method: request.method,
    headers,
    body:
      request.method === "GET" || request.method === "HEAD"
        ? undefined
        : await request.arrayBuffer(),
    redirect: "manual",
  });

  const outgoing = new Headers();
  for (const name of ["content-type", "set-cookie", "location", "content-disposition", "cache-control", "referrer-policy", "x-robots-tag", "x-content-type-options"]) {
    const value = response.headers.get(name);
    if (value) outgoing.set(name, value);
  }

  return new Response(response.body, {
    status: response.status,
    headers: outgoing,
  });
}

export const GET = forward;
export const POST = forward;
export const PUT = forward;
export const PATCH = forward;
export const DELETE = forward;

