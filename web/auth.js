const supabaseUrl = "https://wefvavcncizijgcufldb.supabase.co";
const supabasePublishableKey = "sb_publishable_pVoAtBowjcsnZK2Wws4mQQ_LSnIQJSv";

export async function authenticate() {
  const status = document.querySelector("#auth-status");
  const signInButton = document.querySelector("#sign-in");
  const signOutButton = document.querySelector("#sign-out");
  const redirectTo = new URL("./", document.baseURI).href;
  const callbackUrl = new URL(window.location.href);
  const hashParams = new URLSearchParams(callbackUrl.hash.slice(1));
  const code = callbackUrl.searchParams.get("code");
  const callbackError = callbackUrl.searchParams.get("error_code")
    || callbackUrl.searchParams.get("error")
    || hashParams.get("error_code")
    || hashParams.get("error");

  if (code !== null || callbackError) {
    history.replaceState(history.state, "", redirectTo);
  }

  function reportError(message, error) {
    console.error(message, error);
    status.textContent = message;
  }

  let client;
  let auth;
  try {
    const { createClient } = await import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.121.0/+esm");
    client = createClient(supabaseUrl, supabasePublishableKey, {
      auth: { flowType: "pkce", detectSessionInUrl: false },
    });
    ({ auth } = client);
  } catch (error) {
    reportError("Could not load sign-in. Refresh the page to try again.", error);
    return false;
  }

  signInButton.addEventListener("click", async () => {
    signInButton.disabled = true;
    status.textContent = "Redirecting to Google...";
    try {
      const { error } = await auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo },
      });
      if (error) throw error;
    } catch (error) {
      reportError("Could not start Google sign-in. Try again.", error);
      signInButton.disabled = false;
    }
  });

  if (callbackError) {
    status.textContent = callbackError === "access_denied"
      ? "Google sign-in was cancelled. Try again."
      : "Google sign-in could not be completed. Try again.";
    signInButton.hidden = false;
    return false;
  }

  try {
    const { data, error } = code !== null
      ? await auth.exchangeCodeForSession(code)
      : await auth.getSession();
    if (error) throw error;
    if (data.session) {
      const { data: userData, error: userError } = await auth.getUser();
      if (userError) throw userError;
      if (!userData.user) throw new Error("No signed-in user was returned.");
      const metadata = userData.user.user_metadata || {};
      const playerName = String(
        metadata.full_name || metadata.name || userData.user.email?.split("@")[0] || "",
      ).trim().slice(0, 24) || "Web Player";
      const player = {
        name: playerName,
        userId: userData.user.id,
        client,
        beforeSignOut: null,
      };

      // A reload also tears down the running Pyodide game when another tab signs out.
      auth.onAuthStateChange((event) => {
        if (event === "SIGNED_OUT") window.location.reload();
      });
      signOutButton.addEventListener("click", async () => {
        signOutButton.disabled = true;
        try {
          if (player.beforeSignOut) await player.beforeSignOut();
          const { error } = await auth.signOut({ scope: "local" });
          if (error) throw error;
        } catch (error) {
          reportError("Could not sign out. Try again.", error);
          signOutButton.disabled = false;
        }
      });
      status.textContent = `Signed in as ${playerName}.`;
      signOutButton.hidden = false;
      return player;
    }
    if (code !== null) throw new Error("No session was returned after sign-in.");
    status.textContent = "Sign in with Google to play.";
  } catch (error) {
    reportError("Could not verify your sign-in. Sign in with Google to try again.", error);
  }

  signInButton.hidden = false;
  return false;
}
