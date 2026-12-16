import assert from "node:assert/strict";
import test from "node:test";
import { repeatedSongs } from "../static/spotify.js";

test("Spotify exports yield repeated tracks, not skips, podcasts or history metadata", () => {
  const standard = { artistName: "Test Band", trackName: "Demo", msPlayed: 30000, endTime: "private" };
  const extended = {
    master_metadata_track_name: "DEMO",
    master_metadata_album_artist_name: "Test Band",
    ms_played: 90000,
    platform: "private",
  };
  const songs = repeatedSongs([
    standard, extended, { ...standard, msPlayed: 29999 }, { ...extended, ms_played: 0 },
    { ...standard, artistName: "Another Band" }, { ...standard, trackName: "Other" },
    { episode_name: "A podcast", ms_played: 120000 }, null,
  ]);
  assert.deepEqual(songs, [{ artist: "Test Band", track: "Demo", plays: 2 }]);
});

test("a non-history file cannot offer anything to share", () => {
  assert.throws(() => repeatedSongs({ profile: "not an export" }), /streaming history/);
});
