/** What the API sends back about a user. Matches UserOut in the API. */
export type User = {
  id: string;
  email: string;
  name: string;
};

export type SignupInput = {
  name: string;
  email: string;
  password: string;
};

/** An error from the API, with a message that is safe to show people. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const FALLBACK = "Something went wrong on our side. Please try again.";

/** Turns FastAPI's error body into one readable sentence. */
async function readError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    // Our own errors: { "detail": "Incorrect email or password." }
    if (typeof data.detail === "string") return data.detail;
    // Validation errors: { "detail": [{ "msg": "..." }, ...] }
    if (Array.isArray(data.detail) && typeof data.detail[0]?.msg === "string") {
      return data.detail[0].msg;
    }
  } catch {
    // The body wasn't JSON. Fall through to the friendly default.
  }
  return FALLBACK;
}

/** Sends JSON to the API through Next.js (/api/...) and returns the JSON reply. */
async function postJson<T>(path: string, body: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    // fetch only throws when the request never reached a server.
    throw new ApiError(0, "Can't reach Citadel. Check your connection and try again.");
  }

  if (!res.ok) {
    throw new ApiError(res.status, await readError(res));
  }
  // 204 means "done, nothing to send back", so there's no JSON to read.
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export function login(email: string, password: string, remember = false): Promise<User> {
  return postJson<User>("/auth/login", { email, password, remember });
}

export function signup(input: SignupInput): Promise<User> {
  return postJson<User>("/auth/signup", input);
}

export function logout(): Promise<void> {
  return postJson<void>("/auth/logout", {});
}