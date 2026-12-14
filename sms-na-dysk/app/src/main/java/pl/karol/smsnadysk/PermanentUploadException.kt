package pl.karol.smsnadysk

/** Błąd, którego ponawianie nic nie da (zły token, zły adres, brak dostępu „Każdy”). */
class PermanentUploadException(message: String) : Exception(message)
