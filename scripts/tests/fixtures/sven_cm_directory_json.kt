package org.json

object Registry {
    val responses = mutableMapOf<String, Map<String, Any?>>()
}

class JSONObject(private val fields: Map<String, Any?>) {
    constructor(response: String) : this(Registry.responses[response] ?: error("Malformed JSON"))

    @Suppress("UNCHECKED_CAST")
    fun getJSONObject(name: String): JSONObject = JSONObject(fields[name] as Map<String, Any?>)

    fun getJSONArray(name: String): JSONArray = JSONArray(fields[name] as List<*>)
    fun optString(name: String): String = fields[name] as? String ?: ""
}

class JSONArray(private val values: List<*>) {
    fun length(): Int = values.size
    fun opt(index: Int): Any? = values.getOrNull(index)

    @Suppress("UNCHECKED_CAST")
    fun optJSONObject(index: Int): JSONObject? =
        (opt(index) as? Map<String, Any?>)?.let { JSONObject(it) }
}
