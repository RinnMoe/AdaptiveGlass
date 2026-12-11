package moe.rinn.adaptiveglass.sample

import kotlin.test.Test
import kotlin.test.assertEquals

class CounterTest {
    @Test
    fun incrementsForEachTap() {
        val firstTap = incrementCount(0)
        assertEquals(1, firstTap)
        assertEquals(2, incrementCount(firstTap))
    }

    @Test
    fun stopsAtMaximum() {
        assertEquals(Int.MAX_VALUE, incrementCount(Int.MAX_VALUE))
    }
}
