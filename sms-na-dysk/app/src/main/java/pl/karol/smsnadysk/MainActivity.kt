package pl.karol.smsnadysk

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.material.materialswitch.MaterialSwitch
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout

class MainActivity : AppCompatActivity() {

    private lateinit var config: Config
    private lateinit var swEnabled: MaterialSwitch
    private lateinit var swOtp: MaterialSwitch
    private lateinit var etSenders: TextInputEditText
    private lateinit var etKeywords: TextInputEditText
    private lateinit var etUrl: TextInputEditText
    private lateinit var etToken: TextInputEditText
    private lateinit var permStatus: TextView
    private lateinit var tvStatus: TextView

    private val permLauncher =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { refreshPerms() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        config = try {
            Config.open(this)
        } catch (e: Exception) {
            toast(getString(R.string.err_config))
            finish()
            return
        }
        setContentView(R.layout.activity_main)

        swEnabled = findViewById(R.id.swEnabled)
        swOtp = findViewById(R.id.swOtp)
        etSenders = findViewById(R.id.etSenders)
        etKeywords = findViewById(R.id.etKeywords)
        etUrl = findViewById(R.id.etUrl)
        etToken = findViewById(R.id.etToken)
        permStatus = findViewById(R.id.permStatus)
        tvStatus = findViewById(R.id.tvStatus)

        swEnabled.isChecked = config.enabled
        swOtp.isChecked = config.skipOtp
        etSenders.setText(config.senderFilter)
        etKeywords.setText(config.otpKeywords)
        etUrl.setText(config.scriptUrl)
        showTokenSaved()

        swEnabled.setOnCheckedChangeListener { _, checked -> config.enabled = checked }
        swOtp.setOnCheckedChangeListener { _, checked -> config.skipOtp = checked }
        findViewById<Button>(R.id.btnGrant).setOnClickListener { permLauncher.launch(neededPerms()) }
        findViewById<Button>(R.id.btnSave).setOnClickListener { if (save()) toast(getString(R.string.saved)) }
        findViewById<Button>(R.id.btnTest).setOnClickListener { sendTest() }
        findViewById<Button>(R.id.btnBattery).setOnClickListener { openBattery() }
        findViewById<Button>(R.id.btnAppDetails).setOnClickListener { openAppDetails() }
    }

    override fun onResume() {
        super.onResume()
        if (!::config.isInitialized) return
        refreshPerms()
        refreshStatus()
    }

    private fun refreshStatus() {
        tvStatus.text = Status.get(this) ?: getString(R.string.status_none)
    }

    private fun neededPerms(): Array<String> {
        val list = mutableListOf(Manifest.permission.RECEIVE_SMS)
        if (Build.VERSION.SDK_INT >= 33) list.add(Manifest.permission.POST_NOTIFICATIONS)
        return list.toTypedArray()
    }

    private fun smsGranted(): Boolean =
        ContextCompat.checkSelfPermission(this, Manifest.permission.RECEIVE_SMS) == PackageManager.PERMISSION_GRANTED

    private fun refreshPerms() {
        permStatus.setText(if (smsGranted()) R.string.perm_ok else R.string.perm_missing)
    }

    private fun showTokenSaved() {
        val til = etToken.parent?.parent as? TextInputLayout ?: return
        til.helperText = if (config.token.isNotEmpty()) getString(R.string.token_saved_hint) else null
    }

    private fun save(): Boolean {
        val url = etUrl.text.toString().trim()
        if (url.isNotEmpty() && !Config.isValidScriptUrl(url)) {
            toast(getString(R.string.err_url))
            return false
        }
        config.senderFilter = etSenders.text.toString().trim()
        config.otpKeywords = etKeywords.text.toString().trim()
        config.scriptUrl = url
        val tok = etToken.text.toString()
        if (tok.isNotBlank()) {
            config.token = tok.filterNot { it.isWhitespace() }
            etToken.setText("")
        }
        showTokenSaved()
        config.enabled = swEnabled.isChecked
        config.skipOtp = swOtp.isChecked
        return true
    }

    private fun sendTest() {
        if (!save()) return
        if (config.scriptUrl.isEmpty() || config.token.isEmpty()) {
            toast(getString(R.string.err_fill))
            return
        }
        UploadWorker.enqueue(this, "TEST", "To jest wiadomość testowa z aplikacji SMS na Dysk.", System.currentTimeMillis())
        toast(getString(R.string.test_queued))
        refreshStatus()
    }

    private fun openBattery() {
        val pm = getSystemService(PowerManager::class.java)
        try {
            if (!pm.isIgnoringBatteryOptimizations(packageName)) {
                startActivity(
                    Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).setData(Uri.parse("package:$packageName"))
                )
            } else {
                toast(getString(R.string.battery_already))
                startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            }
        } catch (e: Exception) {
            openAppDetails()
        }
    }

    private fun openAppDetails() {
        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).setData(Uri.parse("package:$packageName")))
    }

    private fun toast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_LONG).show()
}
