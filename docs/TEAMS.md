# Teams file

A course's teams for every evaluation can be put in one JSON file, made by the course website or by hand, and
imported into a world (its **Groups**, then **Upload groups JSON**). One file holds the teams for every evaluation, so BlockLab can switch to each evaluation's teams on its own
when that evaluation starts.

## The file

```json
{
  "format": "blocklab-teams",
  "version": 1,
  "course": "CSC258",
  "term": "2027 Winter",
  "exported": "2027-01-08T14:03:00-05:00",
  "evaluations": [
    {
      "id": "lab1",
      "title": "Lab 1",
      "starts": "2027-01-11T09:00:00-05:00",
      "teams": [
        {"id": "lab1-g01", "section": "PRA0101", "members": [
          {"email": "ann.lee@mail.utoronto.ca", "utorid": "leeann1", "name": "Ann Lee"},
          {"email": "bob.ng@mail.utoronto.ca", "utorid": "ngbob2", "name": "Bob Ng"}
        ]},
        {"id": "lab1-g02", "members": [
          {"email": "cat.wu@mail.utoronto.ca", "utorid": "wucat3", "name": "Cat Wu"}
        ]}
      ]
    },
    {
      "id": "lab2",
      "title": "Lab 2",
      "starts": "2027-01-25T09:00:00-05:00",
      "teams": [
        {"id": "lab2-g01", "members": [{"email": "ann.lee@mail.utoronto.ca"}, {"email": "bob.ng@mail.utoronto.ca"}]},
        {"id": "lab2-g02", "members": [{"email": "cat.wu@mail.utoronto.ca"}]}
      ]
    }
  ]
}
```

| Field | What it is |
|---|---|
| `format`, `version` | always `"blocklab-teams"` and `1` |
| `course`, `term`, `exported` | for people reading the file; BlockLab doesn't use them |
| `evaluations[].id` | the evaluation's short id: lowercase letters and digits, like `lab3` or `project` |
| `evaluations[].title` | its name, like `Lab 3` |
| `evaluations[].starts` | when its teams take over: the evaluation's first session (or its release time), in ISO 8601 with the UTC offset, like `2027-01-11T09:00:00-05:00`. A time without an offset is read in the world's time zone. |
| `teams[].id` | `<evaluation id>-g<number>`, with the number in two digits: `lab3-g07`. Up to 40 letters, digits, `-`, `_` or `.` |
| `teams[].section` | optional: the team's section, like `PRA0101`. Lab sessions can be for one section (see the world's **Settings**). A team without one keeps the section of the team it carries on from. |
| `teams[].members` | each member's institutional email (what they sign in to BlockLab with). A member can be a plain email string or an object with `email`, plus `utorid` and `name` if known. |

Only evaluations with teams belong in the file. A student is in at most one team per evaluation.

## What BlockLab does with it

- The teams of the evaluation that started most recently become the world's groups straight away. If none has started
  yet, the first evaluation's teams do, so students can get in early.
- Each later evaluation's teams become a scheduled change at its `starts` time (shown under the world's **Settings**,
  **Scheduled changes**). Importing the file again replaces those.
- A team keeps its group's copy of the world when its name changes from one evaluation to the next (`lab1-g07` to
  `lab2-g07`): the copy goes to the new team that has most of the old team's members. All the outpost's progress
  carries over. A team made of people from nowhere else starts from the template.
