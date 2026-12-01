package pl.gpsnazadanie.app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** Zapis URL bota: spacje i końcowy „/” są obcinane, reszta adresu zostaje bez zmian. */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [34], application = TestApp::class)
class SettingsUrlTest {

    private val context: Context = ApplicationProvider.getApplicationContext()

    @Test
    fun zapisPrzycinaSpacjeIKoncowyUkosnik() {
        val settings = Settings.get(context)
        settings.botUrl = "  ${UrlRulesTest.WEBHOOK}/  "
        assertEquals(UrlRulesTest.WEBHOOK, settings.botUrl)
        settings.botUrl = UrlRulesTest.WEBHOOK
        assertEquals(UrlRulesTest.WEBHOOK, settings.botUrl)
    }

    @Test
    fun adresZapisanyWczesniejZUkosnikiemJestPoprawianyPrzyOdczycie() {
        // Instalacja sprzed poprawki mogła zapisać adres z końcowym „/”.
        context.getSharedPreferences("test_settings", Context.MODE_PRIVATE).edit()
            .putString("bot_url", "${UrlRulesTest.WEBHOOK}/").commit()
        assertEquals(UrlRulesTest.WEBHOOK, Settings.get(context).botUrl)
    }
}
