-- Apply once to an empty benchmark schema on MySQL 8.
CREATE TABLE orders (
  id BIGINT NOT NULL PRIMARY KEY,
  batch_id INT NOT NULL,
  written_utc DATETIME(6) NOT NULL,
  amount_cents INT NOT NULL,
  payload VARCHAR(960) CHARACTER SET ascii NOT NULL,
  KEY by_batch (batch_id)
) ENGINE=InnoDB;
CREATE TABLE load_log (
  batch_id INT PRIMARY KEY,
  scheduled_utc DATETIME NOT NULL,
  finished_utc DATETIME(6),
  row_count INT NOT NULL
) ENGINE=InnoDB;
