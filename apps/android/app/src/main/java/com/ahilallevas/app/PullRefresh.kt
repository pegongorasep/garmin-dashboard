package com.ahilallevas.app

/** Pull-to-refresh decisions kept free of Android types so they can be unit tested. */
object PullRefresh {
    /** The gesture may start only when the page (and any inner scroller reported by the WebView) is at the very top. */
    fun canPull(scrollY: Int, canScrollUp: Boolean): Boolean = scrollY <= 0 && !canScrollUp

    /** What a pull reloads: the current page, or the last URL when the page failed (no current URL). */
    fun reloadTarget(currentUrl: String?, lastUrl: String?, base: String): String? =
        currentUrl?.takeIf { it.isNotBlank() && it != "about:blank" } ?: lastUrl?.takeIf { it.isNotBlank() } ?: base.takeIf { it.isNotBlank() }
}
