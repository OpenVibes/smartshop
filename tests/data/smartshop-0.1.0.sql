BEGIN TRANSACTION;
CREATE TABLE activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  t REAL NOT NULL,
  who TEXT NOT NULL,
  via TEXT NOT NULL,                              -- web | api | mcp | smartshop | cli
  action TEXT NOT NULL,
  target TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT '{}',
  undo TEXT,                                      -- JSON recipe, null when it can't be undone
  undone_at REAL
);
INSERT INTO "activity" VALUES(1,1796098800.0109992,'Sam','web','collection.create','Home Server','{"collection":1}','{"op":"trash","table":"collections","id":1}',NULL);
INSERT INTO "activity" VALUES(2,1796099400.0179987,'Sam','web','collection.create','Old ideas','{"collection":2}','{"op":"trash","table":"collections","id":2}',NULL);
INSERT INTO "activity" VALUES(3,1796100000.0249982,'Sam','web','ask.create','Find a small UPS','{"ask":1}',NULL,NULL);
INSERT INTO "activity" VALUES(4,1796100600.0299978,'Desk agent','mcp','ask.claim','Find a small UPS','{"ask":1,"worker":"Desk agent"}',NULL,NULL);
INSERT INTO "activity" VALUES(5,1796101200.0349975,'Desk agent','mcp','product.add','UPS 650','{"product":1,"offers":2,"collections":[1],"ask":1}','{"op":"trash","table":"products","id":1}',NULL);
INSERT INTO "activity" VALUES(6,1796101800.0379973,'Desk agent','mcp','ask.done','Find a small UPS','{"ask":1}',NULL,NULL);
INSERT INTO "activity" VALUES(7,1796102400.041997,'Desk agent','mcp','product.add','Switch 8','{"product":2,"offers":1,"collections":[1],"ask":null}','{"op":"trash","table":"products","id":2}',NULL);
INSERT INTO "activity" VALUES(8,1796103000.0439968,'Script','api','collection.create','Desk','{"collection":3}','{"op":"trash","table":"collections","id":3}',NULL);
INSERT INTO "activity" VALUES(9,1796103000.0479965,'Script','api','product.merge','UPS 650','{"product":1,"offers":1,"collections":[3],"ask":null}',NULL,NULL);
INSERT INTO "activity" VALUES(10,1796104200.0539961,'Sam','web','product.update','UPS 650','{"product":1,"fields":["notes","status"]}','{"op":"set","table":"products","id":1,"fields":{"notes":"","status":"idea"}}',NULL);
INSERT INTO "activity" VALUES(11,1796104800.0609956,'Sam','web','offer.price','B: UPS 650','{"product":1,"offer":2,"from":3799.0,"to":3499.0}','{"op":"set","table":"offers","id":2,"fields":{"seller":"B","price":3799.0,"checked_at":1796101200.0339975,"checked_by":"Desk agent","check_error":""}}',NULL);
INSERT INTO "activity" VALUES(12,1796105400.0639954,'SmartShop','smartshop','offer.price','A: Switch 8','{"product":2,"offer":3,"from":2149.0,"to":1999.0}','{"op":"set","table":"offers","id":3,"fields":{"seller":"A","price":2149.0,"checked_at":1796102400.040997,"checked_by":"Desk agent","check_error":""}}',NULL);
INSERT INTO "activity" VALUES(13,1796106600.0709949,'Sam','web','product.add','Gone lamp','{"product":3,"offers":0,"collections":[],"ask":null}','{"op":"trash","table":"products","id":3}',NULL);
INSERT INTO "activity" VALUES(14,1796107200.0779944,'Sam','web','product.trash','Gone lamp','{"product":3}','{"op":"restore","table":"products","id":3}',NULL);
INSERT INTO "activity" VALUES(15,1796107800.0849938,'Sam','web','product.add','Kept lamp','{"product":4,"offers":0,"collections":[],"ask":null}','{"op":"trash","table":"products","id":4}',NULL);
INSERT INTO "activity" VALUES(16,1796108400.0919933,'Sam','web','product.trash','Kept lamp','{"product":4}','{"op":"restore","table":"products","id":4}',1796109600.1019926);
INSERT INTO "activity" VALUES(17,1796109600.1029925,'Sam','web','undo','Kept lamp','{"undid":"product.trash","activity":16}',NULL,NULL);
INSERT INTO "activity" VALUES(18,1796110200.109992,'Sam','web','collection.trash','Old ideas','{"collection":2}','{"op":"restore","table":"collections","id":2}',NULL);
INSERT INTO "activity" VALUES(19,1796110800.1169915,'Sam','web','comparison.create','Shelf','{"comparison":1}','{"op":"trash","table":"comparisons","id":1}',NULL);
INSERT INTO "activity" VALUES(20,1796111400.1209912,'Desk agent','mcp','product.collect','Switch 8','{"product":2,"collection":"Desk"}','{"op":"unlink","id":2,"collection":3}',NULL);
INSERT INTO "activity" VALUES(21,1796112000.1219912,'Desk agent','mcp','product.uncollect','Switch 8','{"product":2,"collection":"Desk"}','{"op":"link","id":2,"collection":3}',NULL);
INSERT INTO "activity" VALUES(22,1796112600.1279907,'Sam','web','ask.create','A quiet fan','{"ask":2}',NULL,NULL);
INSERT INTO "activity" VALUES(23,1796113200.1349902,'Sam','web','ask.cancel','A quiet fan','{"ask":2}',NULL,NULL);
INSERT INTO "activity" VALUES(24,1796113800.1419897,'Sam','web','ask.create','A dock for the desk','{"ask":3}',NULL,NULL);
CREATE TABLE asks(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prompt TEXT NOT NULL,
  collection_id INTEGER,
  budget REAL,                                    -- per item, optional
  agent TEXT NOT NULL DEFAULT '',                 -- wanted agent: '' (any), claude, codex…
  status TEXT NOT NULL DEFAULT 'queued',          -- queued | working | done | failed | cancelled
  worker TEXT NOT NULL DEFAULT '',                -- who picked it up
  lease_until REAL,
  notes TEXT NOT NULL DEFAULT '[]',               -- [{at, text}] progress lines from the agent
  summary TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL,
  started_at REAL,
  finished_at REAL
);
INSERT INTO "asks" VALUES(1,'Find a small UPS',1,5000.0,'','done','Desk agent',NULL,'[{"at":"2026-12-01T04:50:00Z","text":"Picked up by Desk agent."}]','One UPS.','Sam',1796100000.0239983,1796100600.027998,1796101800.0369973);
INSERT INTO "asks" VALUES(2,'A quiet fan',NULL,NULL,'','cancelled','',NULL,'[]','','Sam',1796112600.1269908,NULL,1796113200.1339903);
INSERT INTO "asks" VALUES(3,'A dock for the desk',NULL,NULL,'codex','queued','',NULL,'[]','','Sam',1796113800.1409898,NULL,NULL);
CREATE TABLE collections(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  emoji TEXT NOT NULL DEFAULT '',
  budget REAL,                                    -- for the whole collection, optional
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  trashed_at REAL
);
INSERT INTO "collections" VALUES(1,'home-server','Home Server','','🖥️',5000.0,1796098800.0099993,1796102400.0399971,NULL);
INSERT INTO "collections" VALUES(2,'old-ideas','Old ideas','','',NULL,1796099400.0169988,1796099400.0169988,1796110200.1089921);
INSERT INTO "collections" VALUES(3,'desk','Desk','','',NULL,1796103000.0429969,1796111400.1199913,NULL);
CREATE TABLE comparisons(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  collection_id INTEGER,
  products TEXT NOT NULL DEFAULT '[]',            -- product ids in column order
  verdict TEXT NOT NULL DEFAULT '',
  verdict_by TEXT NOT NULL DEFAULT '',
  verdict_at REAL,
  created_by TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  trashed_at REAL
);
INSERT INTO "comparisons" VALUES(1,'Shelf',NULL,'[1,2]','The UPS first.','Sam',1796110800.1159916,'Sam',1796110800.1159916,1796110800.1159916,NULL);
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE offers(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  seller TEXT NOT NULL,
  domain TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL,
  price REAL,                                     -- null = price unknown
  mrp REAL,                                       -- list price, when the store shows one
  currency TEXT NOT NULL DEFAULT 'INR',
  in_stock INTEGER,                               -- 1, 0 or null (unknown)
  delivery TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  checked_at REAL,                                -- when a price was last seen
  checked_by TEXT NOT NULL DEFAULT '',
  check_error TEXT NOT NULL DEFAULT '',           -- why SmartShop's own check failed last time
  auto_checked_at REAL,                           -- SmartShop's own last try, success or not
  created_at REAL NOT NULL,
  trashed_at REAL
);
INSERT INTO "offers" VALUES(1,1,'A','a.example','https://a.example/u',3999.0,NULL,'INR',NULL,'','',1796101200.0329976,'Desk agent','',NULL,1796101200.0329976,NULL);
INSERT INTO "offers" VALUES(2,1,'B','b.example','https://b.example/u',3499.0,NULL,'INR',NULL,'','',1796104800.0599957,'Sam','',NULL,1796101200.0339975,NULL);
INSERT INTO "offers" VALUES(3,2,'A','a.example','https://a.example/s',1999.0,NULL,'INR',NULL,'','',1796105400.0629954,'SmartShop','',NULL,1796102400.040997,NULL);
INSERT INTO "offers" VALUES(4,1,'C','c.example','https://c.example/u',3700.0,NULL,'INR',NULL,'','',1796103000.0469966,'Script','',NULL,1796103000.0469966,NULL);
CREATE TABLE prices(
  offer_id INTEGER NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
  price REAL NOT NULL,
  at REAL NOT NULL,
  by TEXT NOT NULL DEFAULT ''
);
INSERT INTO "prices" VALUES(1,3999.0,1796101200.0329976,'Desk agent');
INSERT INTO "prices" VALUES(2,3799.0,1796101200.0339975,'Desk agent');
INSERT INTO "prices" VALUES(3,2149.0,1796102400.040997,'Desk agent');
INSERT INTO "prices" VALUES(4,3700.0,1796103000.0469966,'Script');
INSERT INTO "prices" VALUES(2,3499.0,1796104800.0599957,'Sam');
INSERT INTO "prices" VALUES(3,1999.0,1796105400.0629954,'SmartShop');
CREATE TABLE product_collections(
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
  added_at REAL NOT NULL,
  PRIMARY KEY(product_id, collection_id)
);
INSERT INTO "product_collections" VALUES(1,1,1796101200.0309978);
INSERT INTO "product_collections" VALUES(2,1,1796102400.0389972);
INSERT INTO "product_collections" VALUES(1,3,1796103000.0449967);
CREATE TABLE products(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  norm TEXT NOT NULL,                             -- lower-cased name for merging duplicates
  brand TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',               -- one line: what it is
  why TEXT NOT NULL DEFAULT '',                   -- why it fits (usually from the agent)
  notes TEXT NOT NULL DEFAULT '',                 -- the user's own notes
  specs TEXT NOT NULL DEFAULT '[]',               -- [[key, value], …]
  pros TEXT NOT NULL DEFAULT '[]',
  cons TEXT NOT NULL DEFAULT '[]',
  rating REAL, rating_count INTEGER,
  image TEXT,                                     -- sha of images/<sha>.webp
  image_source TEXT NOT NULL DEFAULT '',
  target_price REAL,
  status TEXT NOT NULL DEFAULT 'idea',            -- idea | shortlist | bought | skip
  favorite INTEGER NOT NULL DEFAULT 0,
  ask_id INTEGER,
  added_by TEXT NOT NULL DEFAULT '',
  added_via TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  trashed_at REAL
);
INSERT INTO "products" VALUES(1,'UPS 650','ups 650','','','','','for the shelf','[["Power","650 VA"]]','[]','[]',NULL,NULL,NULL,'',NULL,'shortlist',0,1,'Desk agent','mcp',1796101200.0309978,1796104200.0529962,NULL);
INSERT INTO "products" VALUES(2,'Switch 8','switch 8','','','','','','[["Ports","8"]]','[]','[]',NULL,NULL,NULL,'',NULL,'idea',0,NULL,'Desk agent','mcp',1796102400.0389972,1796105400.0649953,NULL);
INSERT INTO "products" VALUES(3,'Gone lamp','gone lamp','','','','','','[]','[]','[]',NULL,NULL,NULL,'',NULL,'idea',0,NULL,'Sam','web',1796106600.0699949,1796106600.0699949,1796107200.0769944);
INSERT INTO "products" VALUES(4,'Kept lamp','kept lamp','','','','','','[]','[]','[]',NULL,NULL,NULL,'',NULL,'idea',0,NULL,'Sam','web',1796107800.0839939,1796107800.0839939,NULL);
CREATE TABLE schema_version(version INTEGER NOT NULL);
INSERT INTO "schema_version" VALUES(1);
CREATE TABLE tokens(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,                             -- session | key
  name TEXT NOT NULL DEFAULT '',
  prefix TEXT NOT NULL,
  hash TEXT UNIQUE NOT NULL,
  scope TEXT NOT NULL DEFAULT 'full',             -- full | read
  created_at REAL NOT NULL, last_used_at REAL, expires_at REAL
);
INSERT INTO "tokens" VALUES(1,1,'session','testclient','shs_mb-j','bd22f1d573a696996c71ae87c95fa07829499a55a2070a0ecd0e179a68603e76','full',1796098200.0029998,1796125800.2259836,1798717800.2259836);
INSERT INTO "tokens" VALUES(2,1,'key','Desk agent','shk_34tE','7d0dc55475b1ba2634be2a6e2f43fa4e4d3d64dd700c5718f7475cd75c31c75c','full',1796098200.0049996,NULL,NULL);
CREATE TABLE users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL DEFAULT '',
  password TEXT,
  role TEXT NOT NULL DEFAULT 'member',            -- owner | member
  created_at REAL NOT NULL
);
INSERT INTO "users" VALUES(1,'sam@example.com','Sam','scrypt$32768$8$1$becd2abc376eba3452067d230cf8d4df$fc47ee80e7ff5de2e12355260e9478fea26abeee1ddf3d07a73a529d62005dc6','owner',1796098200.0019999);
CREATE INDEX products_norm ON products(norm);
CREATE INDEX offers_product ON offers(product_id);
CREATE INDEX prices_offer ON prices(offer_id, at);
CREATE INDEX asks_status ON asks(status, created_at);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('users',1);
INSERT INTO "sqlite_sequence" VALUES('tokens',2);
INSERT INTO "sqlite_sequence" VALUES('collections',3);
INSERT INTO "sqlite_sequence" VALUES('activity',24);
INSERT INTO "sqlite_sequence" VALUES('asks',3);
INSERT INTO "sqlite_sequence" VALUES('products',4);
INSERT INTO "sqlite_sequence" VALUES('offers',4);
INSERT INTO "sqlite_sequence" VALUES('comparisons',1);
COMMIT;
