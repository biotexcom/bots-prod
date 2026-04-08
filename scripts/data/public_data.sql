SET session_replication_role = replica;

--
-- PostgreSQL database dump
--

-- \restrict DnM7qLTGatA6HbNOcaPhJQPX38qED9gWbenbzZFoVAC3685iBHfCWe6KrAH65bL

-- Dumped from database version 17.6
-- Dumped by pg_dump version 17.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: channel_managers; Type: TABLE DATA; Schema: public; Owner: postgres
--



--
-- Data for Name: commands_messages; Type: TABLE DATA; Schema: public; Owner: postgres
--

INSERT INTO "public"."commands_messages" ("id", "message_id", "created_at", "bot_type", "is_menu") VALUES
	(917, 1542, '2026-02-20 09:43:51.293952', 'kok', true),
	(866, 1482, '2026-02-18 16:21:02.674864', 'leeds_bot', true);


--
-- Data for Name: managers; Type: TABLE DATA; Schema: public; Owner: postgres
--

INSERT INTO "public"."managers" ("id", "telegram_id", "name", "is_active", "created_at", "email", "commands_thread_id", "role", "password", "real_name", "sip_line", "spreadsheet_id") VALUES
	(723, 8439663396, 'Zarina', true, '2026-02-19 09:29:53.892656', NULL, NULL, 'accountant', NULL, NULL, NULL, NULL),
	(721, 7522054697, 'Madina', false, '2026-01-14 08:26:14.536248', NULL, NULL, 'manager', NULL, NULL, NULL, NULL),
	(719, 832151611, 'Aynura', true, '2026-01-09 11:57:58.333355', 'aynuramirzakulova1991@gmail.com', NULL, 'manager', NULL, NULL, NULL, NULL),
	(720, 8401729352, 'Aidyn', true, '2026-01-09 11:57:58.333355', 'aiidynkarabaevaa@gmail.com', NULL, 'manager', NULL, NULL, NULL, NULL),
	(722, 8212105916, 'Inju', false, '2026-02-09 10:39:08.352758', NULL, NULL, 'manager', NULL, NULL, NULL, NULL),
	(726, 999999999, 'Onora', true, '2026-03-09 11:32:06.193795', NULL, NULL, 'owner', NULL, NULL, NULL, NULL),
	(731, 8600100901, 'Nigora', true, '2026-04-01 09:18:57.338209', 'nigora.aubova1@gmail.com', NULL, 'trainee', 'BbkQjUZhrU4A3V', 'YUSUPOVA GULMIRA KHALBAEVNA', '11365', '1Zh-69LLfVcSyXhcYTuc2SaP4Y7m3V1Trqo3KxyBUe6c'),
	(732, 8777684640, 'Zaynab', true, '2026-04-02 11:02:33.987951', 'zaynab.mirzaeva2@gmail.com', NULL, 'trainee', 'g1zdmTzu0XOcOs', 'Sherova Zebuniso', '1893', '19cZflElU5tYJacUe0CLiDMw12pl0kgJr41uaN__wkmM'),
	(730, 8654437024, 'Onora', true, '2026-03-24 10:04:28.074316', 'onora.otahonova@gmail.com', NULL, 'trainee', 'cXOsefF49lhkO0', 'BEKKELDIEVA OYGUZI BAHODIR KIZI', '1299', '10OwCX6skKv8sx2fVVxagM8PIvpuo3C8yCjLMb20rplk'),
	(729, 8494534813, 'Sevinch', true, '2026-03-23 11:26:35.820865', 'sevinch.makhmudova123@gmail.com', NULL, 'trainee', 'CFu9#VX-LKbqG9C', 'ISMOILOVA MOKHINUR IKHTIYOR KIZI', '11203', '1ugv608XVOy2yVo0Yx5CdrK9rfDIIX__ltHHuM7aBEUE'),
	(733, 8542208463, 'Sabina', true, '2026-04-07 10:25:50.036857', 'sabina.nematova123@gmail.com', NULL, 'trainee', 'wAr7VDYaGsCTaL', 'Ramatullaeva Sayora', '3895', '1EvVvkXTp67L1MLH4vOK_CoXIE-n0YiOEshfhyA91lAI');


--
-- Data for Name: owners; Type: TABLE DATA; Schema: public; Owner: postgres
--

INSERT INTO "public"."owners" ("id", "telegram_id", "name", "is_active", "created_at") VALUES
	(1, 999999999, 'Ruslan', true, '2026-01-18 12:05:42.915545');


--
-- Name: channel_managers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('"public"."channel_managers_id_seq"', 1, false);


--
-- Name: commands_messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('"public"."commands_messages_id_seq"', 1039, true);


--
-- Name: managers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('"public"."managers_id_seq"', 733, true);


--
-- Name: owners_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('"public"."owners_id_seq"', 1, true);


--
-- PostgreSQL database dump complete
--

-- \unrestrict DnM7qLTGatA6HbNOcaPhJQPX38qED9gWbenbzZFoVAC3685iBHfCWe6KrAH65bL

RESET ALL;
