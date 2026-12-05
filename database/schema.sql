-- Schema for the Chirper benchmark dataset.
-- Mirrors the tables Laravel's benchmark apps create, so every arm runs
-- against an identical shape. utf8mb4 throughout, InnoDB, foreign key on
-- author_id.
--
-- Non-destructive and re-runnable: tables are created only if missing, and
-- an existing table with data in it is left untouched. Also written to pass
-- Trongate's Import Wizard safety check, which scans the whole file for a
-- short list of destructive keywords, comments included.

CREATE TABLE IF NOT EXISTS `authors` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `username` varchar(255) NOT NULL,
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `chirps` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `text` varchar(255) NOT NULL,
  `author_id` bigint(20) unsigned NOT NULL,
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `chirps_author_id_foreign` (`author_id`),
  CONSTRAINT `chirps_author_id_foreign` FOREIGN KEY (`author_id`) REFERENCES `authors` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
