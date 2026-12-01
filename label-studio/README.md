# Label Studio

Everything needed to run [Label Studio](https://labelstud.io) and collect
human ratings: the Docker setup, the bucket's CORS rule, and the scripts
that build Label Studio tasks and labeling configs. The dataset and the
exports these produce live in [`../data-annotation/`](../data-annotation/).

For the benchmark's results, see the [main README](../README.md#results).
For how the exports in `../data-annotation/` are scored, see
[`../scoring/README.md`](../scoring/README.md).

All commands below are run from inside this folder (`cd label-studio`).

| File                                           | What it's for                                                                                                                                       |
| ---------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`docker-compose.yaml`](docker-compose.yaml)   | Runs Label Studio and its Postgres database locally.                                                                                                |
| [`cors.json`](cors.json)                       | CORS rule applied to the GCS bucket so audio plays in the browser.                                                                                  |
| [`make_tasks.py`](make_tasks.py)               | Builds Label Studio tasks (and `labeling_config.xml`) from the synthesis manifests: naturalness (all 7 models per task) or A/B (2 models per task). |
| [`make_config_ab.py`](make_config_ab.py)       | Generates `labeling_config_ab.xml`, the A/B question config.                                                              |
| [`make_config_radio.py`](make_config_radio.py) | Generates a radio-button config (A/B, or correct/incorrect per clip) as an alternative to `make_config_ab.py`.                                      |

## Architecture overview

The diagram below shows how the benchmark components connect to Label Studio,
from synthesis through rating to export.

```mermaid
flowchart TD
    A["🗄️ GCS bucket\ngs://your-bucket/tts-bench/\nruns/.../batch/ — audio + manifest.jsonl"]
    B["📁 label-studio/manifests/\none *_batch_manifest.jsonl per model"]
    C["⚙️ make_tasks.py + make_config_ab.py\nbuilds tasks.json + labeling configs"]
    D["📄 tasks.json + labeling_config*.xml\nimport file + star or A/B labeling config"]
    E["🏷️ Label Studio project\nconnect bucket · import tasks · rate clips"]
    F["📊 data-annotation/export_*.json\nscored by scoring/"]

    A -->|"(1) download manifests"| B
    B -->|"(2) run scripts"| C
    C --> D
    D -->|"(3) import into Label Studio"| E
    E -->|"(4) export ratings"| F
```

## 1. Infra (Label Studio)

Human ratings are collected in Label Studio, an open-source labeling tool. It
runs on your own machine with Docker Compose, using Postgres as its
database. Raters open it in a web browser, listen to the clips and submit
their scores. The audio stays in the Google Cloud bucket and plays straight
from there.

**You need:** [Docker Desktop](https://www.docker.com/products/docker-desktop/)
and the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), signed
in to an account that can read the bucket.

### What `docker-compose.yaml` sets up

[`docker-compose.yaml`](docker-compose.yaml) runs two containers: the Label
Studio web app, and a Postgres database that stores projects, tasks and
ratings.

| Part                                             | What it does                                                                                                                                                            |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `db` service                                     | Postgres 16, the database. Its data lives in the `pgdata` Docker volume, so it survives restarts. The health check makes Label Studio wait until the database is ready. |
| `label-studio` service                           | The Label Studio app, published on port 8080 (`http://localhost:8080`). It starts only after the database is healthy.                                                   |
| `POSTGRES_*` and `POSTGRE_*`                     | The database name, user and password. The database (`POSTGRES_PASSWORD`) and Label Studio (`POSTGRE_PASSWORD`) must use the same password.                              |
| `LABEL_STUDIO_USERNAME`, `LABEL_STUDIO_PASSWORD` | The admin account created on the first start. Replace the example values (Step 2).                                                                                      |
| `LABEL_STUDIO_DISABLE_SIGNUP_WITHOUT_LINK`       | Closes public sign-up. Raters join only with an invite link (Step 4 under [Create a project and collect ratings](#4-create-a-project-and-collect-ratings)).             |
| `GOOGLE_APPLICATION_CREDENTIALS`                 | Where Label Studio finds the Google credentials it uses to create signed links to the audio (Step 1).                                                                   |
| `./label-studio-data` volume                     | Label Studio's own files, such as uploads and exports. Gitignored.                                                                                                      |
| `./secrets` volume                               | The Google credentials file, mounted read-only. Gitignored.                                                                                                             |
| `restart: unless-stopped`                        | Both containers restart on their own after a reboot or crash, until you run `docker compose down`.                                                                      |

The image tag `heartexlabs/label-studio:latest` pulls the newest release. To
keep every rater on the same version, replace `latest` with a fixed version
number.

### Step 1: Give Label Studio access to the audio

Label Studio needs Google credentials to create short-lived links to the
audio files. Create your local credentials and copy them into `secrets/`,
which the Compose file mounts and `.gitignore` keeps out of git:

```bash
gcloud auth application-default login
mkdir -p secrets
cp ~/.config/gcloud/application_default_credentials.json secrets/adc.json
```

### Step 2: Set your own passwords

Open [`docker-compose.yaml`](docker-compose.yaml) and replace the example
values before the first start:

- `LABEL_STUDIO_USERNAME` and `LABEL_STUDIO_PASSWORD`: the admin account
  you'll sign in with.
- `POSTGRES_PASSWORD` and `POSTGRE_PASSWORD`: the database password. Both
  must be the same.

### Step 3: Start Label Studio

```bash
docker compose up -d
```

Open <http://localhost:8080> and sign in with the admin account from Step 2.
The first start takes a minute while the database is set up. Label Studio
keeps its files in `label-studio-data/` and its database in a Docker volume,
so projects and ratings survive a restart.

```bash
docker compose logs -f label-studio   # watch the startup
docker compose down                   # stop it; data is kept
```

![The Label Studio projects page, with the naturalness project and the two A/B projects](../docs/images/01-projects.jpg)

_The projects page. Each card shows how many tasks are done and how many
ratings were submitted._

### Step 4: Set up CORS on the bucket so the audio plays

> [!IMPORTANT]
> **Without this step, no audio plays.** Tasks import fine and the players
> appear, but each one stays on "Loading file..." and never shows a
> waveform.

**Why it's needed.** When a rater opens a task, Label Studio gives the
browser a short-lived signed link to each clip on
`storage.googleapis.com`. The audio player then downloads the clip with
JavaScript. That's a request from one website (Label Studio) to another
(Google Cloud Storage), and browsers block it unless the bucket says the
first website is allowed. That permission is the bucket's CORS (cross-origin
resource sharing) rule. Opening a clip's link directly in a new tab still
works, which is why this problem can be confusing.

**How to spot it.** Open the browser's developer tools (Cmd+Option+I on Mac,
F12 on Windows) and look at the Console. A CORS failure shows an error like:

```
Access to fetch at 'https://storage.googleapis.com/your-bucket/...' from origin
'http://localhost:8080' has been blocked by CORS policy: No
'Access-Control-Allow-Origin' header is present on the requested resource.
```

**1. Write the rule.** [`cors.json`](cors.json) lists every address raters
use to open Label Studio. A complete example:

```json
[
  {
    "origin": ["http://localhost:8080", "http://192.168.1.20:8080"],
    "method": ["GET", "HEAD", "OPTIONS"],
    "responseHeader": [
      "Content-Type",
      "Range",
      "Content-Range",
      "Accept-Ranges",
      "Content-Length"
    ],
    "maxAgeSeconds": 3600
  }
]
```

- **`origin`** must match the address in the browser's address bar exactly:
  `http` or `https`, the host, and the port, with no trailing slash.
  `http://localhost:8080` and `http://127.0.0.1:8080` count as different
  origins, so list each one raters use.
- **`method`**: the player only reads files, so `GET`, `HEAD` and `OPTIONS`
  are enough.
- **`responseHeader`** must include the range headers, because the player
  downloads audio in parts.

**2. Apply it to the bucket.**

```bash
gcloud storage buckets update gs://your-bucket --cors-file=cors.json
```

**3. Check it was applied.**

```bash
gcloud storage buckets describe gs://your-bucket --format="default(cors_config)"
```

**4. Test it** without Label Studio, by sending the same check a browser
sends. Use any clip's path and one of your origins:

```bash
curl -s -o /dev/null -D - -X OPTIONS \
  -H "Origin: http://localhost:8080" \
  -H "Access-Control-Request-Method: GET" \
  "https://storage.googleapis.com/your-bucket/tts-bench/runs/<run_id>/<provider>/<model>/<voice>/batch/<item_id>.wav"
```

The reply must contain `Access-Control-Allow-Origin: http://localhost:8080`.
If it doesn't, the origin in `cors.json` doesn't match.

**5. Reload Label Studio** with a hard refresh (Cmd+Shift+R on Mac,
Ctrl+Shift+R on Windows). A CORS change can take a few minutes to take
effect, and the browser may cache the old answer for up to `maxAgeSeconds`.

**Raters on other computers.** Raters on the same network open Label Studio
at your computer's network address, for example `http://192.168.1.20:8080`.
That's a different origin, so add it to `cors.json` and apply the rule again.
If your computer's network address changes, update the rule too.

**Still not playing?**

| What you see                          | Likely cause                                       | Fix                                                                                                                                                          |
| ------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| CORS error in the Console             | The address in the browser isn't in `origin`       | Add the exact address, apply, hard refresh                                                                                                                   |
| `403` error in the Console            | The signed link was refused                        | Check `secrets/adc.json` exists and its account can read the bucket (Step 1), and that **Use pre-signed URLs** is on in the project's Cloud Storage settings |
| Audio column shows a raw `gs://` link | No Cloud Storage connection for that bucket        | Connect the bucket in the project (Step 2 under [Create a project and collect ratings](#4-create-a-project-and-collect-ratings))                             |
| Some clips play, others don't         | The task points at a file that isn't in the bucket | Check the path in the task against the bucket                                                                                                                |

## 2. Download the synthesis manifests

`make_tasks.py` reads one `*_batch_manifest.jsonl` file per model from a
local folder. These files come from the synthesis runs stored in the GCS
bucket. You need to download them before running `make_tasks.py`.

### What a manifest contains

Each `manifest.jsonl` in the bucket has one JSON line per synthesised
sentence:

```jsonl
{
  "run_id": "azure-prod",
  "item_id": "BN-ABR-001",
  "audio_path": "runs/azure-prod/azure/neural/bn-BD-NabanitaNeural/batch/BN-ABR-001.wav",
  "text": "...",
  "spoken_form": "...",
  "accepted_variants": "..."
}
```

`audio_path` is relative to the bucket root, so the full GCS path is
`gs://your-bucket/<audio_path>`.

### Where to save them

Save all manifests in `label-studio/manifests/`. This folder is gitignored
(it can be large) and is what `make_tasks.py` reads by default with
`--manifests manifests/`.

```
label-studio/
  manifests/                        ← create this folder
    azure-prod_batch_manifest.jsonl
    elevenlabs-v4_batch_manifest.jsonl
    gemini-3-8_batch_manifest.jsonl
    …one file per model…
```

### How to download them

Each synthesis run writes its manifest to:

```
gs://your-bucket/tts-bench/runs/<run_id>/<provider>/<model>/<voice>/batch/manifest.jsonl
```

Download all manifests for all runs at once:

```bash
mkdir -p manifests
gsutil -m cp \
  "gs://your-bucket/tts-bench/runs/*/*/*/*/batch/manifest.jsonl" \
  manifests/
```

> [!NOTE]
> `gsutil cp` with a wildcard copies every manifest into a flat folder and
> names each file after its basename (`manifest.jsonl`), which would
> overwrite itself. Rename each file to match its `run_id` instead:

```bash
mkdir -p manifests
for run_id in azure-prod elevenlabs-v4 gemini-3-8 soniox-v2 sarvam-v1 indic-f5 openai-tts4o; do
  gsutil cp \
    "gs://your-bucket/tts-bench/runs/${run_id}/**/**/batch/manifest.jsonl" \
    "manifests/${run_id}_batch_manifest.jsonl"
done
```

Adjust the `run_id` list to match your actual synthesis runs. Check what's
available:

```bash
gsutil ls "gs://your-bucket/tts-bench/runs/"
```

## 3. Dataset preparation

[`make_tasks.py`](make_tasks.py) turns the manifests into Label Studio
tasks. For every sentence it shuffles the model order with a fixed seed, so
raters never see which model made which clip. The sentence shown to raters
comes from `azure-prod` when that manifest is present, otherwise the first
manifest alphabetically. This text source does not limit which models are
included in each task.

### Step 1: Generate naturalness tasks (all models)

This produces `tasks.json` (one task per sentence, all benchmark models
shuffled) and `labeling_config.xml` (the stars rating config):

```bash
python3 make_tasks.py \
  --bucket gs://your-bucket/tts-bench \
  --manifests manifests/
```

- **`--bucket`**: the GCS path (`gs://…`) or HTTPS base URL under which the
  `runs/` folder is served. Audio URLs in `tasks.json` are built as
  `<bucket>/<audio_path>`.
- **`--manifests manifests/`**: the folder containing the `*_batch_manifest.jsonl`
  files downloaded in [Section 2](#2-download-the-synthesis-manifests). The
  script reads every file matching `*_batch_manifest.jsonl` in this folder —
  one file per model, all models included.
- **`--text-model`** (optional): override which run supplies the `text` and
  `spoken_form` fields shown to raters. By default, `azure-prod` is used when
  available; otherwise the first run alphabetically is used. This option only
  selects the displayed text, not the models included in the tasks.

Output files (written to the same folder as the script):

| File                  | Contents                                                                |
| --------------------- | ----------------------------------------------------------------------- |
| `tasks.json`          | Label Studio import file — one task per sentence.                       |
| `labeling_config.xml` | Stars rating config — paste this into the project's Labeling Interface. |

### Step 2: Generate the naturalness labeling config (alternative)

`make_tasks.py` writes `labeling_config.xml` automatically. If you need to
regenerate it on its own (for example to change the number of models):

```bash
python3 make_tasks.py \
  --bucket gs://your-bucket/tts-bench \
  --manifests manifests/
# labeling_config.xml is overwritten each time
```

### Step 3: Generate A/B tasks

For an A/B comparison between two specific models, add `--models` and
`--name` so the output doesn't overwrite `tasks.json`:

```bash
python3 make_tasks.py \
  --bucket gs://your-bucket/tts-bench \
  --manifests manifests/ \
  --models gemini-3-8,elevenlabs-v4 \
  --name tasks_gemini_elevenlabs.json
```

`labeling_config.xml` is **not** overwritten when `--models` is given
(since it targets a subset). Use `make_config_ab.py` for the A/B config:

```bash
python3 make_config_ab.py --models 2
```

This writes `labeling_config_ab.xml` — paste this into the A/B project's
Labeling Interface.

### Summary: files written per evaluation type

| Evaluation               | Tasks file          | Labeling config          | Command                                                                                |
| ------------------------ | ------------------- | ------------------------ | -------------------------------------------------------------------------------------- |
| Naturalness (all models) | `tasks.json`        | `labeling_config.xml`    | `make_tasks.py --manifests manifests/`                                                 |
| A/B (two models)         | `tasks_<pair>.json` | `labeling_config_ab.xml` | `make_tasks.py --models A,B --name tasks_<pair>.json` + `make_config_ab.py --models 2` |

---

_Legacy note:_ the old README showed `python3 make_tasks.py --bucket gs://your-bucket/tts-bench`
without `--manifests`. That command only works if manifest files already
exist in the script's directory; passing `--manifests manifests/` makes it
explicit and avoids confusion.

## 4. Create a project and collect ratings

Do this once for each test: one project for the naturalness test, and one for
each A/B pairing.

### Step 1: Create the project

1. On the projects page, click **Create**.
2. Enter a project name and a short description, for example "Bangla TTS
   A/B: Gemini vs ElevenLabs".
3. Open the **Labeling Setup** tab, choose **Custom template**, switch to
   **Code** and paste the config:
   - Naturalness test: `labeling_config.xml`, written by `make_tasks.py`.
   - A/B test: `labeling_config_ab.xml`, written by `make_config_ab.py`.
4. Check the preview on the right, then click **Save**.

You can change the config later under **Settings**, then **Labeling
Interface**.

![The Labeling Interface settings, showing the A/B config in the code editor and a live preview](../docs/images/05-labeling-config.jpg)

_The A/B config in Settings, Labeling Interface. The question is named
`preference` and offers "Audio 1 is Better" and "Audio 2 is Better", with
keyboard shortcuts 1 and 2._

### Step 2: Connect the bucket

The tasks point to the audio with `gs://` links. Connect the bucket so Label
Studio can turn those links into playable audio.

> [!IMPORTANT]
> **Credentials are required.** You must have Google credentials configured
> (see [Step 1 in Section 1](#step-1-give-label-studio-access-to-the-audio))
> before this step. Without them, Label Studio cannot create signed links and
> the audio will not play.

1. Open **Settings**, then **Cloud Storage**, then **Add Source Storage**.
2. Choose **Google Cloud Storage**. Enter the bucket name (`your-bucket`).
   The prefix field is **optional** — leave it blank to cover all runs, or
   enter `tts-bench/runs` to restrict to the benchmark audio.
3. Turn **Use pre-signed URLs** on.
4. Leave **Treat every bucket object as a source file** off, because the
   tasks come from the JSON file you import next.
5. Click **Add Storage**. There's no need to sync it.

### Step 3: Import the tasks

Open the project, click **Import**, upload the tasks file from
[Dataset preparation](#3-dataset-preparation), such as `tasks.json` or
`tasks_gemini_elevenlabs.json`, and click **Import**. Each task is one
sentence with its audio clips.

![The Import Data dialog in Label Studio](../docs/images/06-import.jpg)

_The Import dialog. Upload the JSON tasks file written by `make_tasks.py`._

After the import, the project's task list shows every sentence, whether it
has been rated, and by whom:

![The task list of the naturalness project, showing rated tasks, who rated them, the sentence and audio columns](../docs/images/02-naturalness-task-list.jpg)

_The task list. Each row is one sentence, and the audio columns hold one clip
per model._

### Step 4: Invite the raters

Sign-up is closed unless someone has an invite link
(`LABEL_STUDIO_DISABLE_SIGNUP_WITHOUT_LINK` in the Compose file). To add
raters:

1. Open the menu at the top left and choose **Organization**.
2. Click **Add People** and copy the invite link.
3. Send the link to each rater. They create their own account with it.

Raters should be native Bangla speakers. They don't need to know which model
made which clip: the order is shuffled for every sentence and model names are
never shown.

### Step 5: Rate

Each rater opens the project and clicks **Label All Tasks**. Label Studio
shows one task at a time and moves to the next after each **Submit**.

**Naturalness test.** The rater reads the sentence and its expected spoken
form, plays each clip, and gives it 1 to 5 stars:

| Stars | Meaning                        |
| ----- | ------------------------------ |
| 1     | Unintelligible, or wrong words |
| 2     | Poor, many errors              |
| 3     | Understandable but unnatural   |
| 4     | Good, minor issues             |
| 5     | Natural and fully correct      |

![A naturalness rating task: the sentence, its expected spoken form, a rating guide, and an audio player with a 1 to 5 star rating under each clip](../docs/images/03-naturalness-rating.jpg)

_A naturalness task. Each of the seven clips has its own player and star
rating._

**A/B test.** The rater plays both clips and picks the one that reads the
expected spoken form better. Pressing 1 or 2 on the keyboard picks an
answer.

![An A/B rating task: the sentence, two audio players and the question "Which audio speaks the expected form better?" with two options](../docs/images/04-ab-rating.jpg)

_An A/B task. The rater picks "Audio 1 is Better" or "Audio 2 is Better"._

**Before raters start,** rate one task yourself, export the project (next
step) and check that your answer appears in the file. This confirms the
config saves answers correctly.

### Step 6: Export the ratings

When rating is done, open the project, click **Export**, choose **JSON** and
click **Export**. Use JSON, not JSON-MIN or CSV, because the ranking scripts
read the full JSON format.

![The Export data dialog with the JSON format selected](../docs/images/07-export.jpg)

_Choose JSON, Label Studio's full format, which includes the data and every
rating._

Save the file in [`../data-annotation/`](../data-annotation/). Then score
it — see [`../scoring/README.md`](../scoring/README.md).

## Benchmark results

For the naturalness and A/B results collected with this setup, see
[Section 5 of the main README](../README.md#results).
