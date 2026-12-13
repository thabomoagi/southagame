import { createAuthClient } from "@neondatabase/auth";

const authUrl = import.meta.env.VITE_NEON_AUTH_URL;

if (!authUrl) {
  throw new Error("Missing VITE_NEON_AUTH_URL in frontend/.env.local");
}

export const authClient = createAuthClient(authUrl);

export async function getAccessToken(): Promise<string | null> {
  const { data } = await authClient.getSession();
  const session = data?.session as { token?: string; access_token?: string } | undefined;
  return session?.token ?? session?.access_token ?? null;
}

export async function signUpWithEmail(email: string, password: string, name?: string) {
  return authClient.signUp.email({
    email,
    password,
    name: name?.trim() || email.split("@")[0],
  });
}

export async function signInWithEmail(email: string, password: string) {
  return authClient.signIn.email({
    email,
    password,
  });
}

export async function signOutUser() {
  return authClient.signOut();
}