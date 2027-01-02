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
students.json      students added or removed in the game
sessions.json      who is signed in
worlds/<id>/       one folder per world: world.json, template.json, copies/<group>.json
```

## 2. How sign-in codes are emailed

Sign in as the owner, open **Settings** (under *Server*):

- **Send by**: *Don't email* (codes only appear in the server's console; fine for trying it out), *SMTP mail server*,
  or *this machine's sendmail*.
- **From**: the address emails come from, e.g. `CSC258 BlockLab <you@school.edu>`. Most mail servers need this to be
  the account you sign in with.
- **SMTP**: mail server, port, security (STARTTLS on 587 or SSL on 465), username and password. Microsoft 365
  is `smtp.office365.com`, and Gmail is `smtp.gmail.com` with an app password.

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

On the title screen, pick **Staff** and sign in with your email and password. Down the left are your worlds, and under
**Server** the people and settings that every world shares:

- **Staff** (owners only): type an email and press **Send invite** to invite TAs and instructors. They get a link (valid for 7 days) where
  they choose their name and password. Next to each person is a menu for their role, and a button to
  remove them (not for yourself). *Staff* can enter
  every group's world, edit templates, and manage groups and students; *owners* can also make worlds, change the server's
  settings and add or remove staff.
- **Students**: everyone who can sign in as a student. It starts from the roster file. Type or paste a list
  (one on each line: name, email) and press **Add**, or upload a class list as a CSV file (with a section column, if
  you like). Choose each student's section from the menu next to them. Adding an email again with a
  different name corrects the name. **Remove** stops someone signing in and takes them out of
  their groups, even if they're on the roster file. What you change here is kept in `students.json`; the roster file
  itself isn't touched.
- **Settings** (owners only): the course's name, the time zone new worlds start with, its sections (like `PRA0101`), email, and what
  students can do on the whole server: make new worlds, play the tutorial, and manage groups in their own worlds. The first and the last are off until you turn them on.
  With **Make new worlds** on, a student can have up to three worlds of their own, which only they and the people they add can see. They can
  delete those, and with **Manage groups** on, say who's in them: only people who are students here already. The course's own worlds stay
  yours: the server refuses any change to them from a student. Students can always build and chat, and use the commands each world allows.

## 5. Worlds and groups

As the owner, press **+ New world** on the left: give it a name (e.g. `Lab 1: Logic gates`) and pick normal,
flat or empty, or **From a world file** to start from a world you built playing alone (it's in the `worlds` folder).

New worlds start **hidden** from students. Use **Create template** on the **World** tab to go into the template and build the lab (place the
circuits, signs and so on). Then put students in groups on the world's **Groups** tab:

- **Not in a group** lists the server's students who aren't in one yet. Type a group (like `g01`; a new one is made if
  it doesn't exist) and press Enter, which also moves to the next student. The **×** next to a name takes them out.
- **+ Add**, under the groups: a new group, with its name and its students' emails (or names, for students who are on the server).
- **Upload a groups file**: every group at once. If there are groups already, it asks whether to add to them or replace them all. Either form
  works:

  ```json
  {"ann.lee@mail.utoronto.ca": "g01", "bob.ng@mail.utoronto.ca": "g01", "cat.wu@mail.utoronto.ca": "g02"}
  ```
  ```json
  {"g01": ["ann.lee@mail.utoronto.ca", "bob.ng@mail.utoronto.ca"], "g02": ["cat.wu@mail.utoronto.ca"]}
  ```
- **Section**: a group is in the section its students are all in (see **Students** above). The menu next to a group puts it in a different
  one. Lab sessions on the **Schedule** tab can
  be for one section, so each group can only play in its own. In a groups file, give a group a section with
  `{"g01": {"section": "PRA0101", "members": ["ann.lee@mail.utoronto.ca"]}}`.
- **Download** saves the world's groups as a file, to keep or to upload to another world.
- **Teams file**: with the same button, upload a teams file with every evaluation's teams (see [TEAMS.md](TEAMS.md)). The current
  evaluation's teams become the groups now, and each later evaluation's teams take over at its start. A team that
  carries on under a new name keeps its copy of the world.

Any staff member can edit groups. A student working alone is a group of one. Students who aren't in a world's groups
can't join that world and are told to contact course staff. Anyone you put in a group can sign in, even if they're not
on the roster file. When the groups are ready, open the **World** tab, turn on **Students can see this world** and save.

A world can be used for more than one lab. Groups keep their copies, so work carries over between labs. If a later lab
needs different groups, make a second world from the same template (it's `template.json`, in the world's folder in the course folder: use **From a world
file**) and give it its own groups.

## World settings: when students can play, and what they can do

These are on a world's other tabs. A bar along the bottom shows when something isn't saved yet.

**Schedule**

- **When students can play**: *Any time*, or *Only in lab sessions*. A session is some days of the week and a start
  and end time (e.g. Tu, Th 14:00–16:00), for one section or (left blank) every section. A group with no section can only
  play in the sessions for every section. Add as many as you need, and optionally the dates the sessions run between
  (e.g. the term). Outside the sessions students see when the world opens next and can't join. Five minutes and one
  minute before a session ends they're warned; when it ends they're sent back to the title screen, and their group's
  work is saved. Times are in the **Time zone** chosen here. A new world starts with `"timezone"` in `course.json` if it's
  set, otherwise the time zone of the computer it was made on.
- **Things that happen on their own**, at a date and time (in the world's time zone): give students a book, open the world
  to them, close it, or run commands. Give each one a name, like *Winter starts*. Commands run in the template and in every group's
  copy, as if staff typed them (`/weather storm`, `/time night`, `/season winter`, `/outpost force otemp -10`,
  `/say` and a message). A copy that isn't open at that moment gets them when it's next opened (a `/say` more than
  half an hour late is skipped). A change whose time has passed happens as soon as you save. Each runs once; change
  its time or what it does and it runs again at the new time.

**Permissions**: the game mode (creative or survival), and which chat commands students can use. (They can always build and break
blocks, and never open the script console.) Type those as a list, one on each line: the general ones (`/who`, `/time`, `/weather`,
`/season`, `/mode`), and any that the world's mods add. Students can't use commands that are only for staff (`/give`, `/ores`, and
`/outpost` with anything after it), even if they're in the list.

**How fast food, water and energy go down**, under Permissions, makes a world easier (1/4, 1/3 or 1/2 of the usual speed) or harder (1.5× or 2×). It reaches every
group straight away, also the ones that have started.

**Can't be made**, also under Permissions, lists what can't be made at a worktable or workstation in this world. **+ Add** opens everything
else there's a recipe for, to search or go through kind by kind: click one to add it. The list has a search of its own, and **Remove** beside a thing lets it be made again. It
counts for staff too, and reaches every group when you save. **Back to the original list** undoes your changes.

**World**: its name and **Students can see this world** (new worlds start hidden). **Template** has **Edit template**
(**Create template** until somebody has been in it) and, for owners, **Upload template**, which puts a world file in its place: one you built
playing alone (in the `worlds` folder), or one that comes with BlockLab (in `sites`, like *Wired to Survive*). It replaces everything built in the
template and leaves groups that have started alone. The start of the story, how many people there are and the books that were given carry over. The old
template is kept in `old-templates` in the world's folder. Owners also have the mods here.

**The tutorial** is a world that's always there: it's at the end of every student's list, in the menu on the left for staff, and on the title
screen when you play alone or join a shared world. Anybody can go in as often as they like. It leads them through a first day and night of survival, a step at a time:
moving, digging and building, making things, mining and metal, water and fire, food, a field, animals, fishing, getting a hut ready, a wolf and a storm in the dark, and a
morning after. After it, the *Survival Guide* is for looking things up. Each step allows only what it's about and waits until it's done, and none can be skipped. What's worth
knowing about it stays up until they press **Tab**. Their health, food and water go down as in any world, but nobody can die in it. After the first night they wire up a light behind the hut, and go on to gates, numbers, memory and chips: everything the labs take for granted, without a word about them. At the end they're given the *Survival Guide*, and they can leave, or stay and do as they like. It's a real piece of country (the one behind the title screen, `web/js/meadow.js`), but what
they do there is only in their own browser: it isn't saved, and nobody else is in it.

**Deleting a world** (owners only): at the bottom of the **World** tab, type the world's name and press **Delete world**. It
can't be done while someone is playing in it. The world, with its template and its groups, is moved to the course's
`deleted-worlds` folder. To get one back, move its folder into `worlds` and restart BlockLab.

Changes apply straight away, also to students who are playing. Staff are never limited. The server enforces the
schedule, chat, commands and building; the game mode and the script console are applied in each player's browser.

## Blocks that can't be broken

Lock what a world depends on, so that nobody can take it out by accident. There are two ways, both in the template.

**While you build**, press **K**. Everything you place from then on is locked as it goes down, until you press **K** again; a sign at the top of the screen says so.
In this mode you can also take locked blocks out again, so a mistake is easy to fix.

**Afterwards**, take a **Padlock** from the creative inventory:

- **Right-click** a block to lock it, or to unlock it again.
- **Left-click** two opposite corners to lock everything between them. If all of it was locked already, that unlocks it.
- While you hold the padlock, locked blocks are tinted yellow, and the ones behind a wall near you show as a yellow dot.
- `/lock parts` locks every cable, cover plate, pipe and device that's in the template now. `/unlock parts` and `/unlock all` undo it.

A locked block can't be broken, replaced, or moved by a piston or a machine, and its cable and cover plates stay in. It still works: students can turn
a locked valve, open a locked chest and put wires on a locked plate. Locking in the template also reaches groups that have started, straight away, wherever
their copy still has that block. What a group has already broken isn't put back.

To break a locked block in the template yourself, unlock it first or press **K**. In a group's copy, staff can change locked blocks, to help out. Playing alone,
blocks can be locked in creative mode.

*Wired to Survive* comes with its cables, pipes and devices locked. A template made from it before there were locks needs `/lock parts` once.

## Commands in the template

A command that changes the world, typed in the chat while you're in the template, also runs in every group's copy:
`/time`, `/weather`, `/season`, `/say`, `/give everyone`, `/ores` and the `/outpost` staff commands. Copies that are open get it at once;
the others get it when they're next opened (a `/say` more than half an hour late is skipped). Commands that only tell you
something (`/who`, `/benches`) don't. To change the time or weather in the template
alone, use the script console (the ` key): `game.setTime('noon')` or `game.setWeather('clear')`.
`/mode` is only for you; set the students' game mode under **Permissions**. In one group's copy, a command only affects that copy.

Blocks you place in the template still only reach groups that haven't started yet.

## 6. During a lab

Students sign in, see the worlds that are open with their group ID, and press **Join**. They land in their group's
copy; groupmates see each other there. Someone who joins again from another tab, or after their connection drops, carries on
with their own things, and the earlier window goes back to the title screen.

A world's **Groups** tab shows every group, its members and how many are playing now
(it keeps itself up to date). Search by group, section, name or email, then **Enter** to join that copy (staff can change time, weather and
game mode there). **Reset** throws a group's copy away so they start again from the template next time; the old copy
is kept in the copies folder as a `.bak` file. Changes to the template only affect groups that haven't started yet.

`http://<server>/status` lists which copies are loaded and how many people are in each.

## Adding and removing mods in a world that already exists

A world keeps the mods it was made with. To add more later (for example CSC258, with the
test benches for its labs and assembly for the computer), the owner opens the **World** tab, presses **+ Add** under **Mods**, and **Add** beside the one to add. It goes into the
template and every group's copy straight away, when nobody is playing.

**Remove** beside a mod works the same way, and takes the blocks and items it added out of those worlds. The files are kept first, as they
were, in `before-mods/<date>` in the world's folder: to go back, stop the server and copy them over the ones there.

The list has every mod in the server's `mods/` folder. To add one, put its folder there and restart BlockLab (see [MODS.md](MODS.md)).

To add mods from the command line instead, stop it and run:

```
~/.blocklab-venv/bin/python -m blocklab --course ~/blocklab-csc258 --add-mods <world id> csc258
```

Circuits, electricity, the outpost's devices and machines are in every world.

The world id is the name of its folder in `worlds/`. This changes the template and every group's copy; start the
server again afterwards.


## Mountains and caves

*Wired to Survive* comes with mountains around the middle of the world and a large cave system underneath, with every kind
of ore, including everything the Fabricator uses.

- The ground in the middle keeps its shape (about 80 blocks north of the centre and 100 the other ways), and everything
  people built stays. Below about 42 blocks high, the rock is replaced by the caves and new ore.
- Between the caverns is a maze (`blocklab/caves.py`): narrow passages on three levels that wind, split, climb and meet again, with
  stalactites that drip. Bats live down there, and nothing is heard from outside.
- It's part of the terrain, not of the saved changes, so it adds nothing to the size of the world files.
- Caverns, tunnels, ore amounts and the biggest mountains are listed at the top of `blocklab/land.py`. Changing them
  changes the terrain under worlds that already use it.

## Books

A world can have books: the *Survival Guide* (how to mine, build, cook and stay alive), the ones its mods bring, like the *Lab Manual* in
*Wired to Survive* (a book for each lab), and your own. They're all on the world's **Books** tab, and any staff can change them.

A book is a thing you give to students. It lands in their inventory, with a chat message, and they can keep it there or put it on a bookshelf.
They read it by clicking with it in their hand. The house in *Wired to Survive* has three empty bookshelves.

- **Giving one on a date**: on the **Schedule** tab, under **Things that happen on their own**, press **+ Add** and choose **Give students a book**
  under **What happens**. Then choose the book, when, and which section if you have sections. For a lab book, **Give the rest a week apart**
  adds the labs after it. Someone who joins their group later gets what the group has been given already.
- **Giving one now**: in the chat, `/give everyone lab 3`. In the template it goes to every group; in one group's world, only to them.
- **Someone lost theirs**: join their world (**Groups**, **Enter**) and type `/give Ann lab 3`. If they aren't there, they get it when they come in.
- **The Survival Guide**: everybody has it from when they first join, in every world.
- **Changing one**: press **Edit** beside it. That works for the Survival Guide and the lab books too: what you change is for that world only.
  A book you've changed doesn't get what a newer BlockLab changes in it.
- **Deleting one**: press **Delete** beside it. It's gone for everyone in that world, and **Deleted books** has a button to put it back.
- **Writing one**: press **+ Add** under the books, give it a title, and add chapters. They're written in Markdown, and you can upload
  `.md` files and pictures. The first line of a chapter is its title. Students don't have a book until you give it to them, and they see what
  you change in it later. A chapter you remove is kept in the world's `removed-chapters` folder.

`/give` works for anything: `/give Ann torch 5`, `/give everyone iron ingot 10`.

The server sends a student a book only once somebody in their group has been given it: neither the text nor the pictures of the others reach
their browser. Staff can read everything on the **Books** tab. The files of a mod's books are in its folder, though, so anyone who can see the repository
can read them.

## The outpost (CSC258)


The *Survival Guide* is `blocklab/guide/guide.md`. `tests/test_guide.py` checks its numbers against the game's own, so run it after changing
a rule. The *Lab Manual* is `lab1.md` to `lab7.md` in `blocklab/builtin/outpost/books/`, with the pictures beside them. The pictures are drawn
from the game's own blocks: after changing how a part looks or what it costs, run `python3 tools/book_pictures.py` to draw
them again.

The devices each lab needs are in the creative
inventory: temperature sensors, dials and displays (Lab 3), the furnace, heater, vents and frost light
(Lab 4), the daylight sensor (Lab 5), the bait box, fish store, sensors, arm, reel, chute and cutter (Lab 6),
and the computer, screen, keyboard, serial bus, disk drive, bus cable and mining robot (Lab 7). Students make the parts each lab marks with a
hammer (dials, displays, frost light, clock, radio) with the Fabricator.

Each lab has its own place in *Wired to Survive*, with the signals it needs on cover plates and a clear floor between them. Students make
the parts of their circuit there one at a time, turning each into a chip and clearing it away before the next: the cellar (Lab 2), the weather station (Lab 3), the heating
terrace (Lab 4), the lookout (Lab 5) and the fishing yard (Lab 6).

An **irrigation channel** joined to a tank with water in it fills up, along with every channel joined to it, and keeps the farmland near it
wet. The channels use up a cup of water every ten minutes. When the tank is empty they run dry. In *Wired to Survive* the garden tank feeds
the ones in the greenhouse.

The sols, the rations, the `/outpost` command and the *Lab Manual* are only in a world with the setting `story` at `wired-to-survive`. What can't be made there (the Fabricator, the computer, the
generator, the sensors, lanterns...) is a list you can change, under **Permissions**.

When it's below zero outside at the outpost, it snows instead of raining. The rain sensor and the rain barrel take drizzle and snow as rain.
A mod with temperatures of its own can do the same: set `room.cold` to a function that says whether it's cold enough.

The **Fabricator** has a slot for a schematic, nine for materials and one for what it made. The schematics for the basic parts are on the shelves
over the bench (in a world that has none yet, the chest appears beside it the first time it's opened). It has no buttons: a computer it's plugged into
starts it. A **Circuit Chipper** put beside a circuit turns it into a chip, if the player carries the materials, or into a schematic to print the
chip from. Chips are items: they stack, go in chests, and come out whole with pliers. Right-click a Chipper with no circuit beside it for the
schematic of any design the group has saved. Breaking a part gives half its materials to the player who broke it.

The **computer** opens a small command line. Put a **serial bus** block against it, and more beside that one, for a socket each: a disk drive, a
Fabricator, a chip tester or a radio plugs in by standing on its socket or touching it, or through bus cable. Devices are numbered by socket, from 0 at the computer:

| Command | What it does |
|---|---|
| `dev` | lists the devices (`help` lists every command for them) |
| `dev -# 0 open`, `save NAME`, `run`, `test BENCH`, `eject` | the program on the disk in a disk drive |
| `dev -# 1`, `run N`, `stop` | the Fabricator: what it's doing, print N times, stop |
| `dev -# 2 test BENCH` | runs a test bench on the chip in the tester |
| `dev -# 3 link N`, `send N`, `read` | a radio: its link address, send a byte, show the next picture |

A program lives on a disk, and a disk with a name is an item of its own. No two disks in a world can have the same name.

A **transmitter** sends what's on its wire to every **receiver** on the same channel (right-click either to set it). A channel has one transmitter.

A **conduit** takes a wire through a solid block. Right-click a side of a block with one: the wire goes in there and out of the side across from it, and
right-clicking other sides opens and closes them. A **cover plate** goes on any side of a block and has a name; wires and parts go straight onto it.
Pliers take both out again. All the cables in *Wired to Survive* are conduits, and they show through the walls while you hold a conduit, a plate or pliers.
None of the labs use them, and their schematics aren't on the shelves: give them out from the creative inventory if you want students to have them.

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

The `csc258` mod gives the chip tester every lab's test benches (`/benches` lists them). They run from the computer, or from the tester's own window. Lab 7's
test benches run from the computer, on the program on the disk.

## Labs to work out

*Wired to Survive* comes in two versions, both in `sites`. In `wired-to-survive-hut` each lab has a book that explains everything. In
`wired-to-survive-clues` the book is a few pages: the story, then what goes where. How to build it has to be worked out. They should have done the tutorial first.

- **Goals** at the side of the screen say what should happen, and what's still missing ("There's no light on the roof deck yet."). They tick off when the game sees it working. The next ones show as the first are done.
- **A magnifying glass**, which everybody gets, says what a thing is when it's clicked with it: what a machine does, or what a plug point is for and where it comes out. N does the same for what they're looking at.
- **The breaker box** in the cellar lists every plug point of the labs they've had, and so does the sheet beside it.
- **The computer's** `help` lists its commands, and `help -# 1` explains device 1.
- **Manuals** hang where they're used, and a click opens one. In the house: power by the breaker, and the computer and the workshop over the computer. Water, weather, heating, beacon, fishing and robot each have one where that lab's circuit is built, with its parts in it. A chapter is there once its lab has been given out.
- **A locked case** in each lab opens to something the lab has them work out, such as the output column of a truth table. It holds ready-made parts, which they can also print, so nobody is stuck without it. A wrong try jams it for a minute.

Use it like the other one: as a world's template. Labs are given out the same way (`/give everyone lab 2`, or on the Schedule), and giving one out opens its goals, manual and case. What staff find and open in the
template isn't copied to the groups.

For staff, in any copy: `/clues list` shows the goals, `/clues done ID` ticks one off, `/clues open 3` opens a lab without giving out its book (for trying it alone), and `/clues reset` starts the labs over (what was built stays).

To change what it says: the manuals are in `mods/csc258/clues/manuals`, what things say about themselves is in `machines.md` and `plugs.md` next to that folder, and the computer's in `computer.md`. The books are in `mods/csc258/books`. Worlds that have started show the new text too. Where the manuals hang, the codes and the goals are in
`mods/csc258/labs.py`; worlds that have started hang their manuals again by themselves. Run `python tools/build_clues.py` to build the world for new ones.
