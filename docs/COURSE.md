# Running BlockLab for a course

One BlockLab server runs one course. Staff sign in with a password; students sign in with their institutional email and a
one-time code that is emailed to them. Each world is a **template**: the first time someone in a group joins it, the
group gets its own **copy**, and from then on everyone in that group plays in that copy. Staff can enter any group's
copy, or the template itself.

```
python -m blocklab --course ~/blocklab-csc258 --setup     once: make the course folder and your owner account
python -m blocklab --course ~/blocklab-csc258             run the server
```

## 1. Set up the course (once)

On the machine that will run the server (for example teach.cs):

```
git clone <your BlockLab copy> ~/blocklab && cd ~/blocklab
python3 -m venv ~/.blocklab-venv && ~/.blocklab-venv/bin/pip install -r requirements.txt
~/.blocklab-venv/bin/python -m blocklab --course ~/blocklab-csc258 --setup
```

`--setup` asks for:

- **Course name**, shown on the sign-in screen (e.g. `CSC258 Fall 2026`).
- **Roster file**: a file on this machine with the students' emails. Any format works: a CSV with an email column, or
  one email per line. Every email address in the file is on the roster. The file is re-read when it changes, so you
  can keep updating it during the term.
- **Address** students will open, e.g. `https://blocklab258.teach.cs.toronto.edu`. It is used in staff invite links.
- **Your email, name and password**: you become the **server owner**.

This makes the course folder:

```
course.json        settings (below)
staff.json         staff accounts and open invites (passwords are stored as scrypt hashes)
sessions.json      who is signed in
worlds/<id>/       one folder per world: world.json, template.json, copies/<group>.json
```

## 2. How sign-in codes are emailed

Sign in as the owner, open **Server settings**:

- **Send by**: *Don't email* (codes only appear in the server's console; fine for trying it out), *SMTP mail server*,
  or *this machine's sendmail*.
- **From**: the address emails come from, e.g. `CSC258 BlockLab <you@school.edu>`. Most mail servers need this to be
  the account you sign in with.
- **SMTP**: mail server, port, security (STARTTLS on 587 or SSL on 465), username and password. *Fill in* sets the
  server for Microsoft 365/Outlook or Gmail (Gmail needs an app password).

Press **Save**, then **Send me a test email**; if it fails, it says why. The password is kept in the course folder in a
file only the server's account can read (`email-password`), never in `course.json`, and is never sent back to the
browser. If the environment variable `BLOCKLAB_SMTP_PASSWORD` is set on the server, it is used instead.

The same settings are in `course.json` under `"email"` if you'd rather edit the file (restart BlockLab afterwards).
Whatever the method, every email is also printed in the server's console.

## 3. Run it

```
~/.blocklab-venv/bin/python -m blocklab --course ~/blocklab-csc258 --port 8787
```

To keep it running after you log out, start it in `tmux` or `screen`, or as a user service. Each group's copy is saved
every 30 seconds, when nobody has been in it for two minutes, and when the server stops (Ctrl+C).

**Use HTTPS.** Students type codes and staff type passwords, so don't run it over plain HTTP outside a test. Either:

- put it behind the department's web server or a reverse proxy that handles HTTPS (forward both normal requests and
  WebSockets on `/ws` to `http://localhost:8787`), and start BlockLab with `--bind 127.0.0.1`; or
- give BlockLab a certificate directly: `--cert fullchain.pem --key privkey.pem`.

Ask your systems staff which ports and certificates you can use on teach.cs.

**Several courses on one site.** `--courses DIR` runs every course in DIR from one server, each at its own path:
`DIR/w27/csc258` is served at `/w27/csc258`, and `/` lists the courses. Use the full address
(`https://blocklab.changapp.net/w27/csc258`) as the course's address in `--setup`. Each course keeps its own sign-ins,
even in the same browser. Restart the server after making a new course.

**On teach.cs** (alongside Lectern and Beamer+, started by `changapp.sh`): clone the repo into `~/apps/block-lab`,
install its packages into the shared environment, and add it to `changapp.sh` like the other apps:

```
start_app blocklab "$HOME/apps/block-lab" 5004 \
    "python -m blocklab --courses $HOME/blocklab-courses --port 5004 --bind 127.0.0.1" || failures=$((failures + 1))
```

Every run of `changapp.sh` pulls the latest version, like the other apps. Courses live in `~/blocklab-courses`, outside
the repo. `bash ~/apps/block-lab/deploy/new-course.sh w27 csc258` makes a course; rerun `changapp.sh` to load it.
The Cloudflare tunnel needs one rule, added once, sending `blocklab.changapp.net` to `http://localhost:5004`
(`deploy/tunnel-rule.sh` adds it). New courses don't need tunnel changes.

Without a `changapp.sh`, `deploy/blocklab.sh` starts BlockLab in its own tmux session instead.

## 4. Staff

On the title screen, pick **Staff** and sign in with your email and password. As the owner you can open **Staff** and press
**+ Add staff** to invite TAs and instructors by email. They get a link (valid for 7 days) where they choose their name and password. The menu next to each person changes
their role or removes them: *staff* can enter every group's world, edit templates and manage groups; *owners* can also make
worlds, change the server settings and add or remove staff.

## 5. Worlds and groups

As the owner, open **Worlds** and press **+ New world**: give it a title (e.g. `Lab 1: Logic gates`) and pick normal,
flat or empty, or **From a world file** to start from a world you built playing alone (pause menu, World file).

New worlds start **hidden** from students. Use **Template** to go into the template and build the lab (place the
circuits, signs and so on). Then press **Groups** next to the world to put students in groups:

- **Add to group**: type a student's email and a group ID (like `g01`). Adding someone who's already in a group moves
  them. The **×** next to an email takes them out.
- **Upload groups JSON**: adds everyone in the file (tick **Replace all current groups** to start over). Either form
  works:

  ```json
  {"ann.lee@mail.utoronto.ca": "g01", "bob.ng@mail.utoronto.ca": "g01", "cat.wu@mail.utoronto.ca": "g02"}
  ```
  ```json
  {"g01": ["ann.lee@mail.utoronto.ca", "bob.ng@mail.utoronto.ca"], "g02": ["cat.wu@mail.utoronto.ca"]}
  ```
- **Section**: type the section each group is in (like `PRA0101`) next to it. Lab sessions in the world's **Settings** can
  be for one section, so each group can only play in its own. In a groups file, give a group a section with
  `{"g01": {"section": "PRA0101", "members": ["ann.lee@mail.utoronto.ca"]}}`.
- **Download** saves the world's groups as a file, to keep or to upload to another world.
- **Teams file**: upload a teams file with every evaluation's teams (see [TEAMS.md](TEAMS.md)). The current
  evaluation's teams become the groups now, and each later evaluation's teams take over at its start. A team that
  carries on under a new name keeps its copy of the world.

Any staff member can edit groups. A student working alone is a group of one. Students who aren't in a world's groups
can't join that world and are told to contact course staff. Anyone you put in a group can sign in, even if they're not
on the roster file. When the groups are ready, go back, press **Settings**, tick **Students can see this world** and save.

A world can be used for more than one lab. Groups keep their copies, so work carries over between labs. If a later lab
needs different groups, make a second world from the same template (save it as a world file and use **From a world
file**) and give it its own groups.

## World settings: when students can play, and what they can do

Any staff member can press **Settings** next to a world:

- **Title**, and **Students can see this world** (new worlds start hidden).
- **When students can play**: *Any time*, or *Only during lab sessions*. A session is some days of the week and a start
  and end time (e.g. Tu, Th 14:00–16:00), for one section or (left blank) every section. A group with no section can only
  play in the sessions for every section. Add as many as you need, and optionally the dates the sessions run between
  (e.g. the term). Outside the sessions students see when the world opens next and can't join. Five minutes and one
  minute before a session ends they're warned; when it ends they're sent back to the title screen, and their group's
  work is saved. Times are in the **Time zone** chosen here. A new world starts with `"timezone"` in `course.json` if it's
  set, otherwise the time zone of the computer it was made on.
- **Lab book** (worlds with the outpost mod): which lab's book students can read. See *Lab books* below.
- **Scheduled changes**: things that happen on their own at a date and time (in the world's time zone): open the
  world to students, close it, open a lab book, or run commands. Commands run in the template and in every group's
  copy, as if staff typed them (`/weather storm`, `/time night`, `/givebook 3`, `/outpost force otemp -10`,
  `/say` and a message). A copy that isn't open at that moment gets them when it's next opened (a `/say` more than
  half an hour late is skipped). A change whose time has passed happens as soon as you save. Each runs once; change
  its time or what it does and it runs again at the new time.
- **What students can do**: the game mode (creative or survival), whether they can build and break blocks, chat, open
  the script console, and which chat commands they can use (`/who`, `/time`, `/weather`, `/mode`, and any that mods add).

Changes apply straight away, also to students who are playing. Staff are never limited. The server enforces the
schedule, chat, commands and building; the game mode and the script console are applied in each player's browser.

## Commands in the template

A command that changes the world, typed in the chat while you're in the **Template**, also runs in every group's copy:
`/time`, `/weather`, `/say`, `/givebook`, `/ores` and the `/outpost` staff commands. Copies that are open get it at once;
the others get it when they're next opened (a `/say` more than half an hour late is skipped). Commands that only tell you
something (`/who`, `/benches`) don't. To change the time or weather in the template
alone, use the script console (the ` key): `game.setTime('noon')` or `game.setWeather('clear')`.
`/mode` is only for you; set the students' game mode in **Settings**. In one group's copy, a command only affects that copy.

Blocks you place in the template still only reach groups that haven't started yet.

## 6. During a lab

Students sign in, see the worlds that are open with their group ID, and press **Join**. They land in their group's
copy; groupmates see each other there.

Staff press **Groups** next to a world to see every group, its members, whether its copy has been started and how many
are playing now. Search by group ID or email, then **Enter** to join that copy (staff can change time, weather and
game mode there). **Reset** throws a group's copy away so they start again from the template next time; the old copy
is kept in the copies folder as a `.bak` file. Changes to the template only affect groups that haven't started yet.

`http://<server>/status` lists which copies are loaded and how many people are in each.

## Adding mods to a world that already exists

A world keeps the mods it was made with. To turn more on later (for example the circuits and outpost mods for
CSC258), the owner opens the world's **Settings**, then **Mods**, ticks them and presses **Turn on**. It adds them to the
template and every group's copy straight away, when nobody is playing.

Or, on the server, stop it and run:

```
~/.blocklab-venv/bin/python -m blocklab --course ~/blocklab-csc258 --add-mods <world id> circuits,outpost,machines
```

(`machines` adds water wheels, windmills, lifts, carts and boats: see [MACHINES.md](MACHINES.md).)

The world id is the name of its folder in `worlds/`. This changes the template and every group's copy; start the
server again afterwards.


## Adding mountains and caves to a world

In a world's **Settings**, open **Land** and press **Add mountains and caves** (owner only, when nobody is playing). It
rings the middle of the world with mountains and puts a large cave system underneath, with every kind of ore, including
everything the Fabricator uses. It changes the template only, so groups that start afterwards get it. **Add to groups that
have started** then does the same for the copies that already exist. Neither can be undone from Settings.

- The ground in the middle keeps its shape (about 80 blocks north of the centre and 100 the other ways), and everything
  people built stays. Below about 42 blocks high, the rock is replaced by the caves and new ore.
- It's part of the terrain, not of the saved changes, so it adds nothing to the size of the world files.
- Caverns, tunnels, ore amounts and the biggest mountains are listed at the top of `blocklab/land.py`. Changing them
  changes the terrain under worlds that already use it.

## Lab books (CSC258's outpost)

Each lab in the outpost has a book (the `outpost` mod's `books/lab1.md` to `lab7.md`, with pictures in `assets/`).
Students read it at the book stand in the house, or with **B** anywhere.

Staff can also hand a lab's book to everyone with `/givebook N`, usually as a scheduled change at the time the lab
starts: each player gets the book in their inventory (now, or when they next join), can read it by holding it and
right-clicking, and can keep reading it after the **Lab book** setting moves on.

Students can read only one book at a time: the one for the lab they're doing. In the world's **Settings**, under
**Lab book**, choose which lab is open (or **None**). It applies to every group's copy at once, including copies that
are open right now: players in them are told the new book is open. Staff can read every book, with tabs at the top.

Put a **Book stand (lab book)** in the house in the template. The devices each lab needs are in the creative
inventory: thermometers, dials and displays (Lab 3), the furnace, heater, vents and frost light
(Lab 4), the daylight sensor (Lab 5), the dock's bait box, fish store, sensors, arm, reel, chute and cutter (Lab 6),
and the computer, screen, keyboard, bus cable and mining robot (Lab 7). Students make the parts each book marks with a
hammer (dials, displays, frost light, clock, radio) with the Fabricator.

Staff commands, to set up situations for a demo (`/outpost help` lists them):

| Command | What it does |
|---|---|
| `/outpost force raining\|frozen\|muddy\|clogged\|day 0\|1\|off` | holds a sensor at a value, or lets it follow the weather again |
| `/outpost force otemp N\|off` | holds the outside temperature at N notches (−15 to 15) |
| `/outpost temp house\|green N` | sets the house's or the greenhouse's temperature (it keeps changing from there) |
| `/outpost set house\|garden\|barrel BUCKETS` | fills a tank or the barrel |
| `/outpost bait` | fills the bait box |
| `/outpost robot glitch` | cuts the robot's next picture short |
| `/outpost robot fix` | resets the robot after it drove into water |

The chip tester has every lab's test benches (`/benches` lists them). Lab 7's test benches run in the computer's
window (right-click the computer), on the program pasted there.
