import json
import urllib.parse
import urllib.request

# Alleen de actieve kanalen die geüpdatet moeten worden
CHANNELS = [
    {
        "name": "Al Aoula",
        "tvg_id": "AlAoula.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_aloula_w1dqfwm",
    },
    {
        "name": "Al Aoula Laâyoune",
        "tvg_id": "LaayouneTV.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_laayoune_pgagr52",
    },
    {
        "name": "Arryadia",
        "tvg_id": "Arryadia.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_arryadia_k2tgcj0",
    },
    {
        "name": "Athaqafia",
        "tvg_id": "Athaqafia.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_arrabia_hthcj4p",
    },
    {
        "name": "Al Maghribia",
        "tvg_id": "AlMaghribia.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_almaghribia_83tz85q",
    },
    {
        "name": "Assadissa",
        "tvg_id": "Assadissa.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_assadissa_7b7u5n1",
    },
    {
        "name": "Tamazight TV",
        "tvg_id": "TamazightTV.ma@SD",
        "url": "https://snrt.player.easybroadcast.io/events/73_tamazight_tccybxt",
    },
]


def fetch_fresh_stream_url(raw_url):
  headers = {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0",
      "Referer": "https://snrtlive.ma/",
      "Origin": "https://snrtlive.ma",
  }
  final_stream_url = raw_url

  if "easybroadcast.io/events/" in raw_url:
    api_url = raw_url.replace(
        "easybroadcast.io/events/", "easybroadcast.io/api/events/"
    )
    try:
      req = urllib.request.Request(api_url, headers=headers)
      with urllib.request.urlopen(req) as resp:
        event_data = json.loads(resp.read().decode())
        stream_url = event_data.get("stream") or event_data.get(
            "stream_no_timeshift"
        )

        if stream_url:
          if "playlist_dvr.m3u8" in stream_url:
            base_path = stream_url.rsplit("/", 1)[0]
            parts = stream_url.split("/")
            channel_id = ""
            for p in parts:
              if any(
                  sub in p
                  for sub in [
                      "_w1dqfwm",
                      "_pgagr52",
                      "_k2tgcj0",
                      "_hthcj4p",
                      "_83tz85q",
                      "_7b7u5n1",
                      "_tccybxt",
                  ]
              ):
                channel_id = p
                break

            if channel_id:
              stream_url = f"{base_path}/corp/{channel_id}_480p/chunks_dvr.m3u8"

          token_api_url = f"https://token.easybroadcast.io/all?url={urllib.parse.quote(stream_url)}"
          token_req = urllib.request.Request(token_api_url, headers=headers)

          with urllib.request.urlopen(token_req) as token_resp:
            token_raw = token_resp.read().decode()
            try:
              token_json = json.loads(token_raw)
              t = token_json.get("token")
              tp = token_json.get("token_path", "%2Fapi%2Fevents")
              exp = token_json.get("expires")
              if t:
                token_query = f"token={t}&expires={exp}&token_path={tp}"
              else:
                token_query = token_raw
            except json.JSONDecodeError:
              token_query = token_raw

            separator = "&" if "?" in stream_url else "?"
            final_stream_url = f"{stream_url}{separator}{token_query}"
    except Exception as e:
      print(f"Fout bij ophalen stream voor {raw_url}: {e}")

  return final_stream_url

def update_playlist():
  input_filename = "kanalen.m3u"
  output_filename = "kanalen.m3u"

  # Haal verse URLs op voor de actieve kanalen
  updated_urls = {}
  for channel in CHANNELS:
    updated_urls[channel["tvg_id"]] = fetch_fresh_stream_url(channel["url"])

  try:
    with open(input_filename, "r", encoding="utf-8") as f:
      lines = f.readlines()
  except FileNotFoundError:
    print(f"Bestand {input_filename} niet gevonden!")
    return

  new_lines = []
  i = 0
  while i < len(lines):
    line = lines[i]

    # Als een regel begint met '#' maar GEEN actieve #EXTINF regel is (dus echt commentaar of een uitgeschakeld kanaal), laat het absoluut met rust
    if line.startswith("#") and not line.startswith("#EXTINF:"):
      new_lines.append(line)
      i += 1
      continue

    # Check of het een actieve #EXTINF regel is
    if line.startswith("#EXTINF:"):
      matched_tvg_id = None
      for tvg_id in updated_urls.keys():
        if f'tvg-id="{tvg_id}"' in line:
          matched_tvg_id = tvg_id
          break

      if matched_tvg_id:
        # Dit is een actief kanaal dat we willen verversen
        new_lines.append(line)
        i += 1

        # Sla eventuele oude EXTVLCOPT regels over
        while i < len(lines) and lines[i].startswith("#EXTVLCOPT:"):
          i += 1

        # Voeg de juiste VLC-opties en de verse URL toe
        new_lines.append("#EXTVLCOPT:http-referrer=https://snrtlive.ma/\n")
        new_lines.append("#EXTVLCOPT:http-user-agent=Mozilla/5.0\n")
        new_lines.append(f"{updated_urls[matched_tvg_id]}\n")

        # Sla de oude URL in het originele bestand over
        while (
            i < len(lines)
            and not lines[i].startswith("#EXTINF")
            and not lines[i].startswith("# ———")
            and not lines[i].startswith("#")
            and lines[i].strip() != ""
            and "http" in lines[i]
        ):
          i += 1
        continue

    # Voor alle overige actieve kanalen die niet in CHANNELS staan (zoals 2M, NPO, etc.): kopieer ze netjes mee zonder ze te slopen
    new_lines.append(line)
    i += 1

  with open(output_filename, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

  print(
      f"Bestand '{output_filename}' succesvol bijgewerkt! Al het commentaar en"
      " uitgeschakelde kanalen zijn behouden."
  )


if __name__ == "__main__":
  update_playlist()
