// Spotify's account export and Extended Streaming History use different field names.
export function repeatedSongs(history) {
  if (!Array.isArray(history)) throw new Error("Choose a Spotify streaming history JSON file.");
  const counts = new Map();
  for (const item of history) {
    const track = item?.trackName ?? item?.master_metadata_track_name;
    const artist = item?.artistName ?? item?.master_metadata_album_artist_name;
    const duration = item?.msPlayed ?? item?.ms_played;
    if (typeof track !== "string" || !track.trim() || typeof artist !== "string" || !artist.trim()) continue;
    if (!Number.isFinite(duration) || duration < 30000) continue;
    const key = JSON.stringify([artist.trim(), track.trim()]).toLowerCase();
    if (!counts.has(key)) counts.set(key, { artist: artist.trim(), track: track.trim(), plays: 0 });
    counts.get(key).plays++;
  }
  return [...counts.values()].filter(s => s.plays >= 2).sort((a, b) => b.plays - a.plays);
}

export function songForm(container, profile, onShare) {
  container.innerHTML = `
    <p>Only the chosen title, artist and play count go to the matchmaker. Other demo profiles can see your selection in this tab until you turn it off or reload.</p>
    <form class="song-form">
      <label class="file">Choose a Spotify history file
        <input type="file" accept=".json,application/json">
        <small>StreamingHistory or Streaming_History_Audio JSON. Read on this device only. Plays under 30 seconds are skipped.</small>
      </label>
      <select hidden aria-label="Choose a replayed song"></select>
      <span class="divider">or enter a replay</span>
      <label>Song<input name="track" required maxlength="160" placeholder="Cold Kettle"></label>
      <div class="form-row">
        <label>Artist<input name="artist" required maxlength="160" placeholder="The Lantern Hours"></label>
        <label>Plays<input name="plays" type="number" required min="2" max="1000000" placeholder="87"></label>
      </div>
      <p role="alert"></p>
      <button class="primary" type="submit">Share this song</button>
    </form>`;
  const form = container.querySelector("form");
  const file = form.querySelector("[type=file]");
  const select = form.querySelector("select");
  const error = form.querySelector("[role=alert]");
  const { artist, track, plays } = form.elements;
  file.onchange = async () => {
    const source = file.files[0];
    if (!source) return;
    error.textContent = "";
    select.hidden = true;
    select.replaceChildren();
    artist.value = track.value = plays.value = "";
    try {
      if (source.size > 50 * 1024 * 1024) throw new Error("Choose a single JSON file under 50 MB.");
      const songs = repeatedSongs(JSON.parse(await source.text()));
      if (file.files[0] !== source) return;
      if (!songs.length) throw new Error("No songs with two or more plays in this file.");
      select.add(new Option("Select one song", ""));
      for (const s of songs) select.add(new Option(`${s.track} - ${s.artist} (${s.plays})`));
      select.hidden = false;
      select.onchange = () => {
        const song = songs[select.selectedIndex - 1];
        artist.value = song?.artist ?? "";
        track.value = song?.track ?? "";
        plays.value = song?.plays ?? "";
      };
    } catch (err) {
      error.textContent = err instanceof SyntaxError ? "That file isn't valid JSON." : err.message;
    }
  };
  form.onsubmit = event => {
    event.preventDefault();
    const song = { artist: artist.value.trim(), track: track.value.trim(), plays: plays.valueAsNumber };
    if (!song.artist || !song.track || song.artist.length > 160 || song.track.length > 160) {
      error.textContent = "Use 1 to 160 characters for the title and artist.";
      return;
    }
    const same = (a, b) => a.trim().toLowerCase() === b.toLowerCase();
    if (profile.signals.some(s => s.kind === "replay" && same(s.track, song.track) && same(s.label, song.artist))) {
      error.textContent = "That song is already on this profile. Use its switch to share it.";
      return;
    }
    onShare(song);
  };
}
