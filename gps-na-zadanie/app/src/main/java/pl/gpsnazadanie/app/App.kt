package pl.gpsnazadanie.app

import android.app.Application

open class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Notifications.createChannel(this)
        EventLog.init(this)
    }
}
