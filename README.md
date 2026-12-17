# Online Video Game Store

CS306 Project, Step 3 Part 1. Group 69.

A web app for the administrators of an online video game store. It has two pages:

| Page | Database | What you can do |
|---|---|---|
| Games | MySQL | Add, list, search, filter, edit and delete games |
| Reviews | MongoDB | Add, list, search, filter, edit and delete customer reviews |

## Database design

### MySQL: `game_store`

The four tables from Phase 2, unchanged: `Developer`, `Customer`, `Game` and `Purchase`. The `CREATE TABLE` statements are in `sql/schema.sql` and the sample rows are in `sql/data.sql`.

### MongoDB: `game_store`, collection `reviews`

Each document is one customer's review of one game:

```js
{
  _id: ObjectId("..."),            // created by MongoDB
  game_id: 268910,                 // int, Game.game_id in MySQL
  customer_id: 1,                  // int, Customer.customer_id in MySQL
  rating: 5,                       // int, 1 to 5
  text: "Every boss looks like a 1930s cartoon. ...",
  tags: ["hard", "great art", "co-op"],   // array of strings, can be empty
  created_at: ISODate("2026-09-03T18:20:00Z")
}
```

Reviews fit a document database because each review is read and saved as one unit, and each one can have any number of tags. In MySQL the tags would need an extra table and a join. Here they are an array inside the review.

A review stores only the IDs of the game and the customer, so names are never copied. The page looks the names up in MySQL.

MongoDB cannot have a foreign key to MySQL, so the app does that job:

- A review is saved only if its game and customer exist in MySQL.
- A game that has reviews cannot be deleted.

A game that has purchases cannot be deleted either. MySQL blocks that itself, through the foreign key in `Purchase`.

## Implementation

- **Backend:** Python with Flask
- **MySQL access:** `mysql-connector-python`, using SQL queries with parameters
- **MongoDB access:** PyMongo
- **Interface:** HTML templates (Jinja), CSS, and a few lines of JavaScript for the delete dialog

| File | Purpose |
|---|---|
| `app.py` | The pages and the input validation |
| `db.py` | Connects to both databases, using the settings in `.env` |
| `init_db.py` | Creates both databases and loads the sample data |
| `sql/`, `reviews.json` | MySQL tables and rows, MongoDB sample reviews |
| `templates/`, `static/` | The interface |
| `test_app.py` | Automated tests |

When a form is sent, `app.py` checks every field first. If something is wrong, the form comes back with a list of errors and nothing is saved. If everything is valid, the app runs the SQL statement or the PyMongo call, then shows a success message.

## Setup instructions

You need Python 3.11 or newer, MySQL Server 8 and MongoDB Community Server, with both servers running. Tested on Windows 11 with Python 3.14, MySQL 8.0 and MongoDB 9.0.

### First time

**1. Install the packages.** Open PowerShell in this folder (the one with `app.py`) and run:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
notepad .env
```

**2. Enter your MySQL password.** In Notepad, type your MySQL root password right after `MYSQL_PASSWORD=`, then save and close. It is the same password you use in MySQL Workbench.

**3. Create the databases:**

```powershell
.venv\Scripts\python init_db.py
```

| Message | Meaning |
|---|---|
| `Both databases are ready.` | It worked. |
| `Already exists: ...` | `game_store` is already there, for example from Phase 2. Nothing was changed. See "Start again with clean data" below. |
| `MySQL problem: ... Access denied` | The password in `.env` is wrong. |
| `MySQL problem: ... Can't connect` | MySQL is not running, or the host or port in `.env` is wrong. |
| `MongoDB problem: ...` | MongoDB is not running. |

**4. Start the app:**

```powershell
.venv\Scripts\python app.py
```

Open http://127.0.0.1:5000 in a browser. Keep the PowerShell window open while you use the app, and press Ctrl+C in it to stop.

### Next time

Open PowerShell in this folder and run only step 4.

### Start again with clean data

This **deletes** `game_store` from both MySQL and MongoDB, then builds both again with the sample data:

```powershell
.venv\Scripts\python init_db.py --reset
```

### See the reviews in MongoDB

Open MongoDB Compass, connect to `mongodb://127.0.0.1:27017`, then open `game_store` > `reviews`.

### Run the automated tests

The tests use separate databases called `game_store_test`:

```powershell
.venv\Scripts\python -m unittest -v
```

## Testing

These screenshots show one review going through every operation. After each change, the document was also read directly from MongoDB.

**Insert a new record.** The new review appears at the top of the list.

![Insert](screenshots/2_insert.png)

```
{'_id': ObjectId('6b23e9852a27367aa5848f44'), 'game_id': 1422450, 'customer_id': 6, 'rating': 4,
 'text': 'Screenshot test review.', 'tags': ['free', 'teamwork'],
 'created_at': datetime.datetime(2026, 12, 17, 13, 54, 13, 241000)}
```

**Retrieve records.** All reviews, with the game and customer names from MySQL.

![Retrieve](screenshots/1_retrieve.png)

**Search and filter.** Reviews that contain "co-op" and have 4 stars.

![Search and filter](screenshots/3_search_filter.png)

**Update a record.** The rating and text change. `_id` and `created_at` stay the same.

![Update](screenshots/4_update.png)

```
{'_id': ObjectId('6b23e9852a27367aa5848f44'), 'game_id': 1422450, 'customer_id': 6, 'rating': 2,
 'text': 'Screenshot test review, edited.', 'tags': ['free', 'teamwork'],
 'created_at': datetime.datetime(2026, 12, 17, 13, 54, 13, 241000)}
```

**Delete a record.** The app asks first, then deletes. Afterwards MongoDB has 0 documents with this `_id`.

![Delete confirmation](screenshots/5a_delete_confirm.png)
![Deleted](screenshots/5b_delete.png)

**Submit invalid input.** Nothing is saved and the form lists the errors.

![Invalid input](screenshots/6_invalid.png)

**Games page.** The catalogue from MySQL.

![Games](screenshots/games.png)

**Delete a game that has purchases.** The foreign key in MySQL blocks it.

![Blocked delete](screenshots/game_delete_blocked.png)

## Individual contributions

Ulukan Keskin is the only member of Group 69 and is responsible for both pages (Games and Reviews), the database scripts and the documentation.

## Sample data

Game and developer details were collected from Steam, SteamDB and the web in Phase 2. The customers, purchases and reviews are made up.

## AI usage

This part was made with Claude Code (Anthropic, model Claude Opus 5.5). The AI wrote the code, the interface, the sample customers, purchases and reviews, the tests and this README, and took the screenshots. Ulukan Keskin approved the design and the plan before the AI built it.
