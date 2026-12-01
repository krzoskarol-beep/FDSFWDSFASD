package pl.gpsnazadanie.app

import android.app.Application

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Notifications.createChannel(this)
        EventLog.init(this)
    }
}
