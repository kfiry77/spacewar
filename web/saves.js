const saveFields = [
  "high_score",
  "coins",
  "last_score",
  "next_run_power_shots",
  "next_run_shield_charges",
  "next_run_triple_charges",
  "bonus_ammo_upgrade_level",
  "bonus_hp_upgrade_level",
  "bonus_score_upgrade_level",
  "power_shot_upgrade_level",
  "shield_upgrade_level",
];
const saveDelayMs = 1500;

export async function loadLeaderboard(client) {
  const { data, error } = await client.rpc("top_player_scores");
  if (error) throw error;
  // The player's own row is dropped; the game adds its live high score instead.
  return (data || [])
    .filter((row) => !row.is_me)
    .map((row) => ({ name: String(row.display_name), high_score: Number(row.high_score) || 0 }));
}

export async function loadSave(client, userId) {
  const { data, error } = await client
    .from("player_saves")
    .select(saveFields.join(","))
    .eq("user_id", userId)
    .maybeSingle();
  if (error) throw error;
  return data || {};
}

// Coalesces frequent game saves (coins are saved on every kill) into one write at a time.
export function createSaver(client, userId, displayName, onStatus) {
  let pending = null;
  let timer = null;
  let inFlight = null;

  async function flush() {
    clearTimeout(timer);
    timer = null;
    if (inFlight) await inFlight;
    if (!pending) return;

    const row = { user_id: userId, display_name: displayName, ...pending };
    pending = null;
    inFlight = (async () => {
      const { error } = await client.from("player_saves").upsert(row);
      if (error) {
        console.error("Could not save progress", error);
        pending ??= row;
        onStatus("Could not save progress. Retrying...");
        timer ??= setTimeout(flush, saveDelayMs * 4);
      }
    })();
    await inFlight;
    inFlight = null;
  }

  function save(profileJson) {
    const profile = JSON.parse(profileJson);
    pending = Object.fromEntries(saveFields.map((field) => [
      field,
      Math.max(0, Math.trunc(Number(profile[field]) || 0)),
    ]));
    timer ??= setTimeout(flush, saveDelayMs);
  }

  return { save, flush };
}
