#!/usr/bin/env python3
"""Check Textfox styles in a disposable Waterfox profile."""

from pathlib import Path
import shutil
import tempfile

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT, appearance, layout, moves, pinned, sine, trees


PREFERENCES = {
    "browser.statusbar.enabled": True,
    "browser.tabs.verticalTabs.tree.enabled": True,
    "browser.uidensity": 0,
    "sidebar.revamp": True,
    "sidebar.verticalTabs": True,
    "sidebar.visibility": "always-show",
    "ui.prefersReducedMotion": 0,
}


def check_legacy_config(browser):
    # Reproduce an upgrade that retained the user's unscoped config.css.
    with tempfile.TemporaryDirectory() as tmp:
        theme = Path(tmp)
        shutil.copytree(ROOT / "chrome", theme / "chrome")
        shutil.copyfile(ROOT / "user.js", theme / "user.js")
        (theme / "chrome/config.css").write_text("""
:root { --tf-density: 1.15; --tf-border-width: 7px; }
#back-button { display: flex !important; visibility: visible !important; }
#back-button[disabled] { opacity: 0.35 !important; }
.urlbar-background { border: 1px solid currentColor !important; }
""", encoding="utf-8")
        (theme / "chrome/content-config.css").write_text(
            '@-moz-document url-prefix("about:") { :root { --tf-border-width: 4px; } }',
            encoding="utf-8",
        )
        with gecko_profile(browser, theme_dir=theme) as (_, _, execute):
            assert execute("""
return getComputedStyle(document.documentElement).getPropertyValue("--tf-border-width").trim();
""") == "7px"
            appearance.check_content_isolation(execute, expected_width="4px")
    print("PASS legacy browser rules stay out of pages and about overrides remain independent")


def main():
    args = browser_argument(__doc__, smoke_option=True)
    browser = args.browser
    if not args.smoke:
        check_legacy_config(browser)
    tab_height = "return gBrowser.selectedTab.getBoundingClientRect().height;"
    # Automation otherwise leaves the new tab page empty.
    feeds = {"browser.newtabpage.activity-stream.testing.shouldInitializeFeeds": True}
    with gecko_profile(browser, theme_dir=ROOT, preferences=feeds) as (_, _, execute):
        assert not execute("return Services.prefs.getBoolPref('sidebar.verticalTabs', false);")
        assert execute(tab_height) > 0, "Selected horizontal tab is invisible in a fresh profile"
        layout.check_tab_states(execute, "horizontal")
        moves.check_native_group_colors(execute, "horizontal")
        moves.check_painted_group_colors(execute, "horizontal")
        layout.check_density(execute)
        execute("document.documentElement.style.setProperty('--tf-display-horizontal-tabs', 'none');")
        assert execute(tab_height) == 0, "Explicit horizontal tab override was ignored"
        print("PASS fresh profile shows horizontal tabs and respects explicit hiding")
        execute("document.documentElement.style.removeProperty('--tf-display-horizontal-tabs');")
        if not args.smoke:
            appearance.check_waterfox_appearance(execute, "horizontal")
            layout.check_native_density(execute)
            sine.check_sine_preferences(execute)
            sine.check_sine_area_titles(execute)
        layout.check_short_compact_window(execute)
        appearance.check_navigation_and_icons(execute)
        if not args.smoke:
            layout.check_compact_frame_titles(execute)
            moves.check_tab_drop_position(execute, "horizontal")
            moves.check_native_group_drag(execute, "horizontal")
            moves.check_multiselect_moves(execute, "horizontal")
            moves.check_tab_move_menu(execute, "horizontal")
            moves.check_native_moves_across_groups(execute)
        appearance.check_content_isolation(execute)
        appearance.check_newtab_search(execute)
        appearance.check_compact_logo(execute)
    with gecko_profile(browser, preferences=PREFERENCES, theme_dir=ROOT) as (_, _, execute):
        info = execute("return [Services.appinfo.name, Services.appinfo.version];")
        if info[0].lower() != "waterfox":
            raise RuntimeError(f"This test requires Waterfox, received {info[0]}.")
        print(f"Waterfox {info[1]}")
        assert execute(tab_height) > 0, "Selected vertical tab is invisible"
        assert execute("return document.getElementById('TabsToolbar').getBoundingClientRect().height;") == 0
        layout.check_tab_states(execute, "vertical")
        moves.check_native_group_colors(execute, "vertical")
        moves.check_painted_group_colors(execute, "vertical")
        sine.check_missing_tree_methods(execute)
        sine.check_sine_script_lifecycle(execute)
        layout.check_density(execute, vertical=True)
        sine.check_sine_urlbar_and_status(execute)
        sine.check_sine_trust_indicator(execute)
        layout.check_short_compact_window(execute, vertical=True)
        appearance.check_colors(execute)
        appearance.check_toolbar_contrast(execute)
        appearance.check_field_contrast(execute)
        appearance.check_neutral_status_contrast(execute)
        appearance.check_side_panel_frame(execute)
        appearance.check_tree_button_hover(execute)
        if args.smoke:
            return
        appearance.check_sidebar(execute)
        layout.check_collapsed_tab_frames(execute)
        moves.check_multiselect_moves(execute, "vertical")
        trees.check_collapsed_tree_cues(execute)
        sine.check_sine_area_titles(execute, vertical=True)
        sine.check_sine_tree_guides(execute)
        appearance.check_sine_area_colors(execute)
        layout.check_tab_hover_preview(execute)
        appearance.check_status_and_motion(execute)
        execute("window.fullScreen = false;")
        appearance.check_waterfox_appearance(execute, "vertical")
        layout.check_frame_spacing(execute)
        moves.check_tab_drop_position(execute, "vertical")
        moves.check_native_group_drag(execute, "vertical")
        trees.check_shift_drop_requires_parent(execute)
        trees.check_shift_preserves_native_drops(execute)
        trees.check_tree_reorder_keeps_root(execute)
        trees.check_dragged_parent_carries_branch(execute)
        trees.check_plain_drag_preserves_parent(execute)
        layout.check_compact_frame_titles(execute, vertical=True)
        pinned.check_expanded_pinned_grid(execute)
        pinned.check_pinned_favicon_cache(execute)
        pinned.check_pinned_row_drop(execute)
        moves.check_tab_move_menu(execute, "vertical")
        trees.check_lift_branch(execute)
        trees.check_tree_colors(execute)


if __name__ == "__main__":
    main()
