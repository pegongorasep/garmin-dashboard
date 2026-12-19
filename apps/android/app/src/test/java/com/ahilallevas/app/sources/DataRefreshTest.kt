package com.ahilallevas.app.sources

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DataRefreshTest {
    @Test fun onlyRunsThatChangedSomethingRefresh() {
        assertTrue(DataRefresh.changedData(RunResult.Done(1, 0, 0)))
        assertTrue(DataRefresh.changedData(RunResult.Done(0, 1, 0)))
        assertTrue(DataRefresh.changedData(RunResult.Done(0, 0, 2)))
        assertFalse(DataRefresh.changedData(RunResult.Done(0, 0, 0)))
        assertFalse(DataRefresh.changedData(RunResult.Failed("net")))
        assertFalse(DataRefresh.changedData(RunResult.NotConnected))
    }

    @Test fun afterRunCallsTheListenerOnlyWhenChanged() {
        var calls = 0
        DataRefresh.listener = { calls++ }
        DataRefresh.afterRun(RunResult.Done(0, 0, 0))
        assertEquals(0, calls)
        DataRefresh.afterRun(RunResult.Done(2, 0, 0))
        assertEquals(1, calls)
        DataRefresh.listener = null
        DataRefresh.afterRun(RunResult.Done(2, 0, 0))   // no page open: nothing happens
        assertEquals(1, calls)
    }
}
