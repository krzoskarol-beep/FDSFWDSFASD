package pl.karol.smsnadysk

import org.junit.Assert.assertEquals
import org.junit.Test

class SmsReceiverGroupTest {
    @Test fun joinsPartsPerSenderKeepingFirstTime() {
        val out = SmsReceiver.group(
            listOf(
                SmsReceiver.Part("+1312", "Ala ma ", 10),
                SmsReceiver.Part("BANK", "Przelew", 11),
                SmsReceiver.Part("+1312", "kota", 12),
                SmsReceiver.Part(null, null, 13),
            )
        )
        assertEquals(
            listOf(
                SmsReceiver.Incoming("+1312", "Ala ma kota", 10),
                SmsReceiver.Incoming("BANK", "Przelew", 11),
                SmsReceiver.Incoming("nieznany", "", 13),
            ),
            out,
        )
    }
}
