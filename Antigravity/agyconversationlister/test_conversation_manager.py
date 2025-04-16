#!/usr/bin/env python3
r"""
Tier 1 Isolated Automated Test Suite for agy_conversation_manager.py

Runs 100% inside a temporary directory (monkeypatching GEMINI_ROOT and external
executables), so it NEVER touches any real files under ~/.gemini.
Cleans up all temporary files on completion.
"""

import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

import agy_conversation_manager as acm


SUMMARIES_SCHEMA = """
CREATE TABLE `conversation_summaries` (
    `conversation_id` text,
    `title` text NOT NULL DEFAULT "",
    `preview` text NOT NULL DEFAULT "",
    `step_count` integer NOT NULL DEFAULT 0,
    `last_modified_time` datetime NOT NULL,
    `workspace_uris` text NOT NULL,
    `status` text NOT NULL DEFAULT "",
    `source` text NOT NULL DEFAULT "",
    `project_id` text NOT NULL DEFAULT "",
    `agent_name` text NOT NULL DEFAULT "",
    `parent_conversation_id` text NOT NULL DEFAULT "",
    `nesting_depth` integer NOT NULL DEFAULT 0,
    `battle_id` text NOT NULL DEFAULT "",
    `winning_conversation_id` text NOT NULL DEFAULT "",
    `not_fully_idle` numeric NOT NULL DEFAULT false,
    `killed` numeric NOT NULL DEFAULT false,
    `last_user_input_time` datetime NOT NULL,
    `last_user_input_step_index` integer NOT NULL DEFAULT -1,
    `app_data_dir` text NOT NULL DEFAULT "",
    `raw_summary` blob,
    `group_id` text NOT NULL DEFAULT "",
    PRIMARY KEY (`conversation_id`)
);
CREATE VIRTUAL TABLE conversations_fts USING fts5(
    conversation_id UNINDEXED,
    chunk_index UNINDEXED,
    title,
    user_body
);
"""


def init_summaries_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    con.executescript(SUMMARIES_SCHEMA)
    con.commit()
    con.close()


def insert_summary(
    db_path: Path,
    conv_id: str,
    title: str = "",
    preview: str = "",
    workspace_uris: str = "",
    app_data_dir: str = "",
    source: str = "",
) -> None:
    con = sqlite3.connect(str(db_path))
    con.execute(
        """
        INSERT OR REPLACE INTO conversation_summaries (
            conversation_id, title, preview, step_count, last_modified_time,
            workspace_uris, source, last_user_input_time, app_data_dir
        ) VALUES (?, ?, ?, 5, '2026-12-01 12:00:00', ?, ?, '2026-12-01 12:00:00', ?)
        """,
        (conv_id, title, preview, workspace_uris, source, app_data_dir),
    )
    con.execute(
        "INSERT INTO conversations_fts (conversation_id, chunk_index, title, user_body) VALUES (?, 0, ?, ?)",
        (conv_id, title, preview),
    )
    con.commit()
    con.close()


def create_conv_db(db_path: Path, conv_id: str, payload: str, use_wal: bool = False) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    if use_wal:
        con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE trajectory_meta (trajectory_id TEXT PRIMARY KEY, cascade_id TEXT)")
    con.execute("CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_payload TEXT)")
    con.execute("INSERT INTO trajectory_meta VALUES (?, ?)", (conv_id, conv_id))
    con.execute("INSERT INTO steps VALUES (0, ?)", (payload,))
    con.commit()
    con.close()


def read_conv_db_payload(db_path: Path) -> str:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    row = con.execute("SELECT step_payload FROM steps WHERE idx = 0").fetchone()
    con.close()
    return row[0] if row else ""


class TestConversationManagerIsolated(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="agy_mgr_test_")
        self.root = Path(self.tmp_dir.name)
        self.orig_gemini_root = acm.GEMINI_ROOT
        acm.GEMINI_ROOT = self.root

        # Create realistic workspace directories inside tmp
        self.ws_cli = self.root / "ws_cli"
        self.ws_app = self.root / "ws_app"
        self.ws_cli.mkdir()
        self.ws_app.mkdir()

        # Init source directories
        for d in ("antigravity-cli", "antigravity", "antigravity-ide"):
            (self.root / d / "conversations").mkdir(parents=True, exist_ok=True)
            (self.root / d / "brain").mkdir(parents=True, exist_ok=True)
        for d in ("antigravity-cli", "antigravity"):
            (self.root / d / "annotations").mkdir(parents=True, exist_ok=True)
            init_summaries_db(self.root / d / "conversation_summaries.db")

        # 1. CLI-only conversation
        self.id_cli = "11111111-1111-1111-1111-111111111111"
        create_conv_db(
            self.root / "antigravity-cli" / "conversations" / f"{self.id_cli}.db",
            self.id_cli,
            "cli-secret-payload",
            use_wal=True,
        )
        (self.root / "antigravity-cli" / "annotations" / f"{self.id_cli}.pbtxt").write_text(
            'title:"CLI 測試對話"\n', encoding="utf-8"
        )
        (self.root / "antigravity-cli" / "brain" / self.id_cli).mkdir(parents=True)
        (self.root / "antigravity-cli" / "brain" / self.id_cli / "task.md").write_text(
            "cli artifact", encoding="utf-8"
        )
        insert_summary(
            self.root / "antigravity-cli" / "conversation_summaries.db",
            self.id_cli,
            title="CLI Summary Title",
            workspace_uris=f'["{self.ws_cli.as_uri()}"]',
            app_data_dir="antigravity-cli",
        )

        # 2. Merged conversation (exists in BOTH Antigravity App and Antigravity IDE)
        self.id_merged = "22222222-2222-2222-2222-222222222222"
        app_db = self.root / "antigravity" / "conversations" / f"{self.id_merged}.db"
        ide_db = self.root / "antigravity-ide" / "conversations" / f"{self.id_merged}.db"
        create_conv_db(app_db, self.id_merged, "merged-app-payload", use_wal=True)
        create_conv_db(ide_db, self.id_merged, "merged-ide-payload")
        ide_db.with_suffix(".done").write_text("", encoding="utf-8")
        # Make app_db slightly newer than ide_db
        os.utime(ide_db, (1700000000, 1700000000))
        os.utime(app_db, (1700001000, 1700001000))
        (self.root / "antigravity" / "annotations" / f"{self.id_merged}.pbtxt").write_text(
            "last_user_view_time:{seconds:1793245595 nanos:680000000}\n", encoding="utf-8"
        )
        (self.root / "antigravity" / "brain" / self.id_merged).mkdir(parents=True)
        (self.root / "antigravity" / "brain" / self.id_merged / "app_note.md").write_text(
            "from app brain", encoding="utf-8"
        )
        (self.root / "antigravity-ide" / "brain" / self.id_merged).mkdir(parents=True)
        (self.root / "antigravity-ide" / "brain" / self.id_merged / "ide_note.md").write_text(
            "from ide brain", encoding="utf-8"
        )
        insert_summary(
            self.root / "antigravity" / "conversation_summaries.db",
            self.id_merged,
            title="",
            preview="這是 App 預覽摘要第一行\n第二行不應出現",
            workspace_uris=f'["{self.ws_app.as_uri()}"]',
            app_data_dir="antigravity",
        )

        # 3. App-only conversation
        self.id_app_only = "33333333-3333-3333-3333-333333333333"
        create_conv_db(
            self.root / "antigravity" / "conversations" / f"{self.id_app_only}.db",
            self.id_app_only,
            "app-only-payload",
        )
        (self.root / "antigravity" / "brain" / self.id_app_only).mkdir(parents=True)
        (self.root / "antigravity" / "brain" / self.id_app_only / "report.md").write_text(
            "app only report", encoding="utf-8"
        )
        insert_summary(
            self.root / "antigravity" / "conversation_summaries.db",
            self.id_app_only,
            title="App 獨立對話",
            workspace_uris=f'["{self.ws_app.as_uri()}"]',
            app_data_dir="antigravity",
        )

        # 4. IDE-only conversation (no summary in App DB)
        self.id_ide_only = "44444444-4444-4444-4444-444444444444"
        ide_only_db = self.root / "antigravity-ide" / "conversations" / f"{self.id_ide_only}.db"
        create_conv_db(ide_only_db, self.id_ide_only, "ide-only-payload")
        (self.root / "antigravity-ide" / "brain" / self.id_ide_only).mkdir(parents=True)
        (self.root / "antigravity-ide" / "brain" / self.id_ide_only / "ide_only.md").write_text(
            "ide only brain", encoding="utf-8"
        )

    def tearDown(self) -> None:
        acm.GEMINI_ROOT = self.orig_gemini_root
        tmp_path = Path(self.tmp_dir.name)
        self.tmp_dir.cleanup()
        self.assertFalse(tmp_path.exists(), "Temporary test directory was not cleaned up!")

    # T1 & T2: Scan, Title Priority, and Deduplication/Merging
    def test_t1_t2_scan_and_merge_duplicates(self) -> None:
        items = acm.scan_all_conversations()
        by_id = {x.conv_id: x for x in items}

        # Total 4 unique conversations (merged App+IDE counted once, not twice)
        self.assertEqual(len(items), 4)
        self.assertSetEqual(set(by_id.keys()), {self.id_cli, self.id_merged, self.id_app_only, self.id_ide_only})

        # T1: pbtxt overrides summaries.title
        self.assertEqual(by_id[self.id_cli].title, "CLI 測試對話")
        self.assertEqual(by_id[self.id_cli].source_label, "agy CLI")

        # T2: Merged App + IDE
        merged = by_id[self.id_merged]
        self.assertEqual(merged.source_label, "Antigravity App, Antigravity IDE")
        self.assertEqual(merged.source_dirs, {"antigravity", "antigravity-ide"})
        self.assertEqual(merged.title, "這是 App 預覽摘要第一行")
        self.assertEqual(int(merged.last_modified.timestamp()), 1700001000)

        # Size should include BOTH App and IDE files + brains
        expected_app_sz = acm.calc_conversation_size(
            self.root / "antigravity", self.id_merged, self.root / "antigravity" / "conversations" / f"{self.id_merged}.db"
        )
        expected_ide_sz = acm.calc_conversation_size(
            self.root / "antigravity-ide", self.id_merged, self.root / "antigravity-ide" / "conversations" / f"{self.id_merged}.db"
        )
        self.assertEqual(merged.size_bytes, expected_app_sz + expected_ide_sz)

        # IDE-only fallback title
        self.assertEqual(by_id[self.id_ide_only].title, "(無標題)")
        self.assertEqual(by_id[self.id_ide_only].source_label, "Antigravity IDE")

    # T3: GUI Filter, Search, Sort
    def test_t3_gui_filter_search_sort(self) -> None:
        with mock.patch.object(acm, "scan_wsl_conversations", return_value=(True, "", [])):
            try:
                app = acm.ConversationManagerApp()
            except tk.TclError as exc:
                self.skipTest(f"No display available for Tk GUI test: {exc}")
            app.withdraw()
            try:
                self.assertEqual(len(app.tree.get_children()), 4)

                # Uncheck CLI & IDE -> App + merged App/IDE remain (2 items)
                app.source_vars["antigravity-cli"].set(False)
                app.source_vars["antigravity-ide"].set(False)
                app.apply_filter()
                self.assertSetEqual(set(app.tree.get_children()), {self.id_merged, self.id_app_only})

                # Uncheck App too -> 0 items
                app.source_vars["antigravity"].set(False)
                app.apply_filter()
                self.assertEqual(len(app.tree.get_children()), 0)

                # Re-enable all and search by Chinese title
                for v in app.source_vars.values():
                    v.set(True)
                app.search_var.set("獨立對話")
                app.apply_filter()
                self.assertEqual(list(app.tree.get_children()), [self.id_app_only])

                # Clear search & sort by ID ascending
                app.search_var.set("")
                app.sort_by("id")
                self.assertEqual(
                    list(app.tree.get_children()),
                    [self.id_cli, self.id_merged, self.id_app_only, self.id_ide_only],
                )
            finally:
                app.destroy()

    # T4: Rename across all source types + special chars
    def test_t4_rename_all_sources(self) -> None:
        by_id = {x.conv_id: x for x in acm.scan_all_conversations()}

        # 1. Rename CLI with Chinese, quotes, and backslash
        new_cli_name = r'CLI "進階" 測試\路徑'
        ok, _ = acm.rename_conversation(by_id[self.id_cli], new_cli_name)
        self.assertTrue(ok)

        # 2. Rename merged App+IDE (must preserve existing last_user_view_time in pbtxt)
        ok, _ = acm.rename_conversation(by_id[self.id_merged], "合併對話新名稱")
        self.assertTrue(ok)
        pbtxt_content = (self.root / "antigravity" / "annotations" / f"{self.id_merged}.pbtxt").read_text(encoding="utf-8")
        self.assertIn("last_user_view_time:{seconds:1793245595 nanos:680000000}", pbtxt_content)
        self.assertIn('title:"合併對話新名稱"', pbtxt_content)

        # 3. Rename IDE-only (syncs to antigravity annotations)
        ok, _ = acm.rename_conversation(by_id[self.id_ide_only], "IDE 專屬新名稱")
        self.assertTrue(ok)

        # Re-scan and verify all titles persisted cleanly
        refreshed = {x.conv_id: x for x in acm.scan_all_conversations()}
        self.assertEqual(refreshed[self.id_cli].title, new_cli_name)
        self.assertEqual(refreshed[self.id_merged].title, "合併對話新名稱")
        self.assertEqual(refreshed[self.id_ide_only].title, "IDE 專屬新名稱")

        # Verify SQLite summaries DB also updated
        con = sqlite3.connect(str(self.root / "antigravity" / "conversation_summaries.db"))
        row = con.execute(
            "SELECT title FROM conversation_summaries WHERE conversation_id = ?", (self.id_merged,)
        ).fetchone()
        con.close()
        self.assertEqual(row[0], "合併對話新名稱")

    # T5: Migrate (Move & Copy) to agy CLI and verify complete integrity
    def test_t5_migrate_move_and_copy_to_cli(self) -> None:
        by_id = {x.conv_id: x for x in acm.scan_all_conversations()}

        # Already in CLI -> should refuse safely
        ok, msg = acm.migrate_to_agy_cli(by_id[self.id_cli], remove_source=True)
        self.assertFalse(ok)
        self.assertIn("已經存在", msg)

        # 1. MOVE merged (App + IDE) -> agy CLI
        with mock.patch("shutil.which", return_value=None):
            ok, msg = acm.migrate_to_agy_cli(by_id[self.id_merged], remove_source=True)
        self.assertTrue(ok, msg)

        # Verify destination in antigravity-cli is COMPLETE
        cli_db = self.root / "antigravity-cli" / "conversations" / f"{self.id_merged}.db"
        self.assertTrue(cli_db.exists())
        self.assertEqual(read_conv_db_payload(cli_db), "merged-app-payload")
        self.assertTrue((self.root / "antigravity-cli" / "annotations" / f"{self.id_merged}.pbtxt").exists())
        self.assertTrue((self.root / "antigravity-cli" / "brain" / self.id_merged / "app_note.md").exists())
        self.assertTrue((self.root / "antigravity-cli" / "brain" / self.id_merged / "ide_note.md").exists())

        # Verify summary row migrated with app_data_dir='antigravity-cli'
        con = sqlite3.connect(str(self.root / "antigravity-cli" / "conversation_summaries.db"))
        row = con.execute(
            "SELECT app_data_dir, preview FROM conversation_summaries WHERE conversation_id = ?",
            (self.id_merged,),
        ).fetchone()
        con.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "antigravity-cli")
        self.assertIn("App 預覽摘要", row[1])

        # Verify BOTH original App and IDE sources were COMPLETELY removed
        self.assertFalse((self.root / "antigravity" / "conversations" / f"{self.id_merged}.db").exists())
        self.assertFalse((self.root / "antigravity" / "annotations" / f"{self.id_merged}.pbtxt").exists())
        self.assertFalse((self.root / "antigravity" / "brain" / self.id_merged).exists())
        self.assertFalse((self.root / "antigravity-ide" / "conversations" / f"{self.id_merged}.db").exists())
        self.assertFalse((self.root / "antigravity-ide" / "conversations" / f"{self.id_merged}.done").exists())
        self.assertFalse((self.root / "antigravity-ide" / "brain" / self.id_merged).exists())

        # Verify App summaries DB no longer has the moved row
        con = sqlite3.connect(str(self.root / "antigravity" / "conversation_summaries.db"))
        cnt = con.execute(
            "SELECT COUNT(*) FROM conversation_summaries WHERE conversation_id = ?", (self.id_merged,)
        ).fetchone()[0]
        con.close()
        self.assertEqual(cnt, 0)

        # 2. COPY (remove_source=False) App-only -> agy CLI
        ok, msg = acm.migrate_to_agy_cli(by_id[self.id_app_only], remove_source=False)
        self.assertTrue(ok, msg)
        self.assertTrue((self.root / "antigravity-cli" / "conversations" / f"{self.id_app_only}.db").exists())
        self.assertTrue((self.root / "antigravity" / "conversations" / f"{self.id_app_only}.db").exists())
        self.assertEqual(
            read_conv_db_payload(self.root / "antigravity-cli" / "conversations" / f"{self.id_app_only}.db"),
            "app-only-payload",
        )

    # T6: Complete deletion (single, multi, with/without brain)
    def test_t6_delete_complete_and_keep_brain(self) -> None:
        by_id = {x.conv_id: x for x in acm.scan_all_conversations()}

        # Delete App-only with delete_brain=False -> brain stays, db & summary gone
        ok, msg = acm.delete_conversation(by_id[self.id_app_only], delete_brain=False)
        self.assertTrue(ok, msg)
        self.assertFalse((self.root / "antigravity" / "conversations" / f"{self.id_app_only}.db").exists())
        self.assertTrue((self.root / "antigravity" / "brain" / self.id_app_only / "report.md").exists())

        # Multi-delete CLI + Merged (App+IDE) with delete_brain=True
        with mock.patch("shutil.which", return_value=None):
            for cid in (self.id_cli, self.id_merged):
                ok, msg = acm.delete_conversation(by_id[cid], delete_brain=True)
                self.assertTrue(ok, msg)

        # Verify ZERO leftovers for CLI and Merged across all directories and DBs
        for sub in ("conversations", "annotations", "brain"):
            for src in ("antigravity-cli", "antigravity", "antigravity-ide"):
                d = self.root / src / sub
                if d.exists():
                    for p in d.iterdir():
                        self.assertNotIn(self.id_cli, p.name)
                        self.assertNotIn(self.id_merged, p.name)

        for src in ("antigravity-cli", "antigravity"):
            con = sqlite3.connect(str(self.root / src / "conversation_summaries.db"))
            cnt = con.execute(
                "SELECT COUNT(*) FROM conversation_summaries WHERE conversation_id IN (?, ?)",
                (self.id_cli, self.id_merged),
            ).fetchone()[0]
            fts_cnt = con.execute(
                "SELECT COUNT(*) FROM conversations_fts WHERE conversation_id IN (?, ?)",
                (self.id_cli, self.id_merged),
            ).fetchone()[0]
            con.close()
            self.assertEqual(cnt, 0)
            self.assertEqual(fts_cnt, 0)

    # T7: Open conversation commands on Windows (mocked subprocess, guarantees zero Windows regression)
    def test_t7_open_conversation_launch_commands_windows(self) -> None:
        by_id = {x.conv_id: x for x in acm.scan_all_conversations()}

        with mock.patch.object(acm.sys, "platform", "win32"):
            # 1. agy CLI with valid workspace
            with mock.patch("shutil.which", return_value=r"C:\fake\agy.exe"), mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_in_agy_cli(by_id[self.id_cli])
                self.assertTrue(ok)
                popen.assert_called_once()
                args, kwargs = popen.call_args
                self.assertEqual(args[0], ["cmd.exe", "/k", r"C:\fake\agy.exe", "-r", self.id_cli])
                self.assertEqual(Path(kwargs["cwd"]), self.ws_cli)

            # 2. agy CLI when original workspace was deleted -> cwd=None, still succeeds
            deleted_ws_item = by_id[self.id_cli]
            deleted_ws_item.workspace = str(self.root / "nonexistent_dir_xyz")
            with mock.patch("shutil.which", return_value=r"C:\fake\agy.exe"), mock.patch("subprocess.Popen") as popen:
                ok, msg = acm.open_in_agy_cli(deleted_ws_item)
                self.assertTrue(ok)
                self.assertIn("不存在", msg)
                _, kwargs = popen.call_args
                self.assertIsNone(kwargs["cwd"])

            # 3. Antigravity App
            fake_app_exe = self.root / "Antigravity.exe"
            fake_app_exe.write_text("", encoding="utf-8")
            with mock.patch.object(acm, "ANTIGRAVITY_APP_EXE", fake_app_exe), mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_in_desktop_app(by_id[self.id_app_only])
                self.assertTrue(ok)
                popen.assert_called_once_with([str(fake_app_exe)])

            # 4. Antigravity IDE with workspace
            fake_ide_exe = self.root / "Antigravity IDE.exe"
            fake_ide_exe.write_text("", encoding="utf-8")
            with mock.patch.object(acm, "ANTIGRAVITY_IDE_EXE", fake_ide_exe), mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_in_desktop_ide(by_id[self.id_merged])
                self.assertTrue(ok)
                popen.assert_called_once_with([str(fake_ide_exe), str(self.ws_app)])

    # T8: Cross-platform workspace URI formatting & Ubuntu/Linux launch commands
    def test_t8_linux_workspace_and_launch_commands(self) -> None:
        # Workspace URI formatting on both platforms
        with mock.patch.object(acm.sys, "platform", "win32"):
            self.assertEqual(
                acm.format_workspace('["file:///C:/Users/demo/my%20repo"]'),
                r"C:\Users\demo\my repo",
            )
        with mock.patch.object(acm.sys, "platform", "linux"):
            self.assertEqual(
                acm.format_workspace('["file:///media/Server-Thor/ms5586"]'),
                "/media/Server-Thor/ms5586",
            )
            self.assertEqual(
                acm.format_workspace('["file:///home/ting/my%20repo"]'),
                "/home/ting/my repo",
            )

        by_id = {x.conv_id: x for x in acm.scan_all_conversations()}

        with mock.patch.object(acm.sys, "platform", "linux"):
            # 1. agy CLI on native Ubuntu (non-WSL) with gnome-terminal and valid workspace
            def fake_which_gnome(name: str, path=None):
                mapping = {
                    "agy": "/home/user/.local/bin/agy",
                    "gnome-terminal": "/usr/bin/gnome-terminal",
                    "bash": "/bin/bash",
                }
                return mapping.get(name)

            with (
                mock.patch.object(acm, "is_wsl", return_value=False),
                mock.patch.dict(os.environ, {"SHELL": "/bin/bash", "TERMINAL": ""}, clear=False),
                mock.patch("shutil.which", side_effect=fake_which_gnome),
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, msg = acm.open_in_agy_cli(by_id[self.id_cli])
                self.assertTrue(ok, msg)
                self.assertIn("gnome-terminal", msg)
                popen.assert_called_once()
                args, kwargs = popen.call_args
                self.assertEqual(args[0][0], "/usr/bin/gnome-terminal")
                self.assertIn(f"--working-directory={self.ws_cli}", args[0])
                self.assertIn("--", args[0])
                self.assertIn(self.id_cli, args[0][-1])
                self.assertEqual(Path(kwargs["cwd"]), self.ws_cli)
                self.assertTrue(kwargs["start_new_session"])

            # 1b. agy CLI on WSL2 Ubuntu -> prefers Windows Terminal + wsl.exe (Ubuntu console, NOT uxterm)
            def fake_which_wsl(name: str, path=None):
                mapping = {
                    "agy": "/home/ting/.local/bin/agy",
                    "wt.exe": "/mnt/c/Users/tingsung/AppData/Local/Microsoft/WindowsApps/wt.exe",
                    "wsl.exe": "/mnt/c/Windows/System32/wsl.exe",
                    "x-terminal-emulator": "/usr/bin/x-terminal-emulator",
                    "uxterm": "/usr/bin/uxterm",
                    "bash": "/bin/bash",
                }
                return mapping.get(name)

            with (
                mock.patch.object(acm, "is_wsl", return_value=True),
                mock.patch.dict(
                    os.environ,
                    {"SHELL": "/bin/bash", "TERMINAL": "", "WSL_DISTRO_NAME": "ubuntu22.04", "USER": "ting"},
                    clear=False,
                ),
                mock.patch("shutil.which", side_effect=fake_which_wsl),
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, msg = acm.open_in_agy_cli(by_id[self.id_cli])
                self.assertTrue(ok, msg)
                self.assertIn("Windows Terminal", msg)
                args, kwargs = popen.call_args
                argv = args[0]
                self.assertEqual(
                    argv[:7],
                    [
                        "/mnt/c/Users/tingsung/AppData/Local/Microsoft/WindowsApps/wt.exe",
                        "-w",
                        "new",
                        "new-tab",
                        "--title",
                        "agy CLI",
                        "--",
                    ],
                )
                self.assertIn("wsl.exe", argv)
                self.assertIn("-d", argv)
                self.assertIn("ubuntu22.04", argv)
                self.assertIn("-u", argv)
                self.assertIn("ting", argv)
                self.assertIn("--cd", argv)
                self.assertIn(str(self.ws_cli), argv)
                self.assertIn("-lic", argv)
                self.assertIn(self.id_cli, argv[-1])
                # Must not contain ';' because wt.exe treats ';' as command separator
                self.assertNotIn(";", argv[-1])
                self.assertIsNone(kwargs["cwd"])
                self.assertTrue(kwargs["start_new_session"])

            # 2. agy CLI fallback to x-terminal-emulator / uxterm when workspace does not exist
            deleted_ws_item = by_id[self.id_cli]
            deleted_ws_item.workspace = str(self.root / "nonexistent_dir_xyz")

            def fake_which_xte(name: str, path=None):
                mapping = {
                    "agy": "/usr/local/bin/agy",
                    "uxterm": "/usr/bin/uxterm",
                    "bash": "/bin/bash",
                }
                return mapping.get(name)

            with (
                mock.patch.object(acm, "is_wsl", return_value=False),
                mock.patch.dict(os.environ, {"SHELL": "/bin/bash", "TERMINAL": ""}, clear=False),
                mock.patch("shutil.which", side_effect=fake_which_xte),
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, msg = acm.open_in_agy_cli(deleted_ws_item)
                self.assertTrue(ok, msg)
                self.assertIn("不存在", msg)
                args, kwargs = popen.call_args
                self.assertEqual(args[0][0], "/usr/bin/uxterm")
                self.assertIn("-fa", args[0])
                self.assertIn("Ubuntu Mono", args[0])
                self.assertIn("-e", args[0])
                self.assertIsNone(kwargs["cwd"])
                self.assertTrue(kwargs["start_new_session"])

            # 3. Antigravity App on Linux: direct binary & xdg-open fallback
            bin_dir = self.root / "bin"
            bin_dir.mkdir(exist_ok=True)
            fake_app_bin = bin_dir / "antigravity"
            fake_app_bin.write_text("", encoding="utf-8")
            with mock.patch.object(acm, "ANTIGRAVITY_APP_EXE", fake_app_bin), mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_in_desktop_app(by_id[self.id_app_only])
                self.assertTrue(ok)
                popen.assert_called_once_with([str(fake_app_bin)], start_new_session=True)

            missing_app_bin = bin_dir / "no_such_antigravity"
            with (
                mock.patch.object(acm, "ANTIGRAVITY_APP_EXE", missing_app_bin),
                mock.patch("shutil.which", side_effect=lambda n, path=None: "/usr/bin/xdg-open" if n == "xdg-open" else None),
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, _ = acm.open_in_desktop_app(by_id[self.id_app_only])
                self.assertTrue(ok)
                popen.assert_called_once_with(["/usr/bin/xdg-open", "antigravity://"], start_new_session=True)

            # 4. Antigravity IDE on Linux with workspace
            fake_ide_bin = bin_dir / "antigravity-ide"
            fake_ide_bin.write_text("", encoding="utf-8")
            with mock.patch.object(acm, "ANTIGRAVITY_IDE_EXE", fake_ide_bin), mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_in_desktop_ide(by_id[self.id_merged])
                self.assertTrue(ok)
                popen.assert_called_once_with([str(fake_ide_bin), str(self.ws_app)], start_new_session=True)

    # T9: Open folder on Windows and Ubuntu/Linux
    def test_t9_open_folder_windows_and_linux(self) -> None:
        existing_db = self.root / "antigravity-cli" / "conversations" / f"{self.id_cli}.db"
        missing_db = self.root / "antigravity-cli" / "conversations" / "missing.db"

        # Windows: explorer /select, <file> and explorer <parent>
        with mock.patch.object(acm.sys, "platform", "win32"):
            with mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_folder_for_path(existing_db)
                self.assertTrue(ok)
                popen.assert_called_once_with(["explorer", "/select,", str(existing_db)])
            with mock.patch("subprocess.Popen") as popen:
                ok, _ = acm.open_folder_for_path(missing_db)
                self.assertTrue(ok)
                popen.assert_called_once_with(["explorer", str(missing_db.parent)])

        # Linux: D-Bus ShowItems succeeds -> highlights file without needing xdg-open
        with mock.patch.object(acm.sys, "platform", "linux"):
            ok_proc = mock.Mock(returncode=0)
            with (
                mock.patch("shutil.which", side_effect=lambda n, path=None: f"/usr/bin/{n}" if n in ("dbus-send", "xdg-open") else None),
                mock.patch("subprocess.run", return_value=ok_proc) as run_mock,
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, _ = acm.open_folder_for_path(existing_db)
                self.assertTrue(ok)
                run_mock.assert_called_once()
                popen.assert_not_called()

            # Linux: D-Bus fails -> cleanly falls back to xdg-open on parent folder
            fail_proc = mock.Mock(returncode=1)
            with (
                mock.patch("shutil.which", side_effect=lambda n, path=None: f"/usr/bin/{n}" if n in ("dbus-send", "xdg-open") else None),
                mock.patch("subprocess.run", return_value=fail_proc),
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, _ = acm.open_folder_for_path(existing_db)
                self.assertTrue(ok)
                popen.assert_called_once_with(["/usr/bin/xdg-open", str(existing_db.parent)], start_new_session=True)

    # T10: WSL (wsl -u ting) integration on Windows host
    def test_t10_wsl_integration_windows_host(self) -> None:
        wsl_bridge = acm.wsl_bridge
        self.assertIsNotNone(wsl_bridge)
        wsl_cid = "55555555-5555-5555-5555-555555555555"
        fake_raw = {
            "distro": "Ubuntu-22.04",
            "home": "/home/ting",
            "items": [
                {
                    "conv_id": wsl_cid,
                    "sources": [
                        [
                            "wsl:antigravity-cli",
                            "WSL (agy CLI)",
                            f"/home/ting/.gemini/antigravity-cli/conversations/{wsl_cid}.db",
                        ]
                    ],
                    "title": "WSL Linux 除錯對話",
                    "workspace": "/home/ting/myproj",
                    "size_bytes": 2 * 1024 * 1024,
                    "last_modified": 1734567890.0,
                }
            ],
        }

        with mock.patch.object(acm.sys, "platform", "win32"):
            with mock.patch.object(wsl_bridge, "scan_wsl_raw", return_value=(True, "", fake_raw)):
                ok, err, wsl_items = acm.scan_wsl_conversations()
                self.assertTrue(ok, err)
                self.assertEqual(len(wsl_items), 1)
                item = wsl_items[0]
                self.assertTrue(item.is_wsl_item)
                self.assertEqual(item.uid, f"wsl::{wsl_cid}")
                self.assertEqual(item.source_label, "WSL (agy CLI)")
                self.assertEqual(item.wsl_distro, "Ubuntu-22.04")
                self.assertEqual(
                    item.primary_wsl_path,
                    f"/home/ting/.gemini/antigravity-cli/conversations/{wsl_cid}.db",
                )

            # Open WSL conversation in new CMD
            with (
                mock.patch.object(wsl_bridge, "find_wsl_executable", return_value=r"C:\Windows\System32\wsl.exe"),
                mock.patch("subprocess.Popen") as popen,
            ):
                ok, msg = wsl_bridge.open_wsl_in_cmd(item.conv_id, item.workspace)
                self.assertTrue(ok, msg)
                args, _ = popen.call_args
                self.assertEqual(args[0][:6], ["cmd.exe", "/k", r"C:\Windows\System32\wsl.exe", "-u", "ting", "--"])
                self.assertIn("/home/ting/myproj", args[0][-1])
                self.assertIn(wsl_cid, args[0][-1])

            # Rename & Delete delegate to wsl_bridge
            with mock.patch.object(wsl_bridge, "rename_wsl", return_value=(True, "ok")) as ren_mock:
                ok, _ = acm.rename_conversation(item, "新 WSL 名稱")
                self.assertTrue(ok)
                ren_mock.assert_called_once_with(wsl_cid, ["wsl:antigravity-cli"], "新 WSL 名稱")

            with mock.patch.object(wsl_bridge, "delete_wsl", return_value=(True, "ok")) as del_mock:
                ok, _ = acm.delete_conversation(item, delete_brain=True)
                self.assertTrue(ok)
                del_mock.assert_called_once()

            # Open WSL folder via \\wsl.localhost
            with mock.patch("os.path.exists", return_value=True), mock.patch("subprocess.Popen") as popen:
                ok, _ = wsl_bridge.open_wsl_folder_in_explorer(item.wsl_distro, item.primary_wsl_path)
                self.assertTrue(ok)
                popen.assert_called_once_with(
                    [
                        "explorer",
                        "/select,",
                        rf"\\wsl.localhost\Ubuntu-22.04\home\ting\.gemini\antigravity-cli\conversations\{wsl_cid}.db",
                    ]
                )

    # T11: Subagent filtering matches /resume by default (hidden unless toggled on)
    def test_t11_hide_subagents_by_default(self) -> None:
        sub_id = "66666666-6666-6666-6666-666666666666"
        sub_agent_id = "77777777-7777-7777-7777-777777777777"
        create_conv_db(
            self.root / "antigravity-cli" / "conversations" / f"{sub_id}.db",
            sub_id,
            "subagent-payload",
        )
        create_conv_db(
            self.root / "antigravity-cli" / "conversations" / f"{sub_agent_id}.db",
            sub_agent_id,
            "research-subagent-payload",
        )
        con = sqlite3.connect(str(self.root / "antigravity-cli" / "conversation_summaries.db"))
        con.execute(
            """
            INSERT INTO conversation_summaries (
                conversation_id, title, preview, step_count, last_modified_time,
                workspace_uris, source, last_user_input_time, app_data_dir,
                parent_conversation_id, nesting_depth
            ) VALUES (?, '內部子代理任務', '', 2, '2026-12-01 12:05:00', '', '', '2026-12-01 12:05:00', 'antigravity-cli', ?, 1)
            """,
            (sub_id, self.id_cli),
        )
        con.execute(
            """
            INSERT INTO conversation_summaries (
                conversation_id, title, preview, step_count, last_modified_time,
                workspace_uris, source, last_user_input_time, app_data_dir,
                agent_name, parent_conversation_id, nesting_depth
            ) VALUES (?, '', 'Inspect every image in Batch 1', 2, '2026-12-01 12:06:00', '', '', '2026-12-01 12:06:00', 'antigravity-cli', 'research', '', 0)
            """,
            (sub_agent_id,),
        )
        con.commit()
        con.close()

        by_id = {x.conv_id: x for x in acm.scan_all_conversations()}
        self.assertTrue(by_id[sub_id].is_subagent)
        self.assertEqual(by_id[sub_id].parent_id, self.id_cli)
        self.assertTrue(by_id[sub_agent_id].is_subagent)
        self.assertFalse(by_id[self.id_cli].is_subagent)

        with mock.patch.object(acm, "scan_wsl_conversations", return_value=(True, "", [])):
            try:
                app = acm.ConversationManagerApp()
            except tk.TclError as exc:
                self.skipTest(f"No display available for Tk GUI test: {exc}")
            app.withdraw()
            try:
                # Default: both subagents are hidden (matches /resume)
                self.assertNotIn(sub_id, app.tree.get_children())
                self.assertNotIn(sub_agent_id, app.tree.get_children())
                self.assertEqual(len(app.tree.get_children()), 4)

                # Toggle "顯示子代理" on -> both subagents appear
                app.show_subagents_var.set(True)
                app.apply_filter()
                self.assertIn(sub_id, app.tree.get_children())
                self.assertIn(sub_agent_id, app.tree.get_children())
                self.assertEqual(len(app.tree.get_children()), 6)
            finally:
                app.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
