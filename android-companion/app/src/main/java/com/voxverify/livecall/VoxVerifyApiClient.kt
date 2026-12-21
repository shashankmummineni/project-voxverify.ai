package com.voxverify.livecall

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.Retrofit
import retrofit2.http.Body
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import java.util.concurrent.TimeUnit

@Serializable
data class StartSessionRequest(
    @SerialName("source_platform") val sourcePlatform: String = "android",
    @SerialName("capture_mode") val captureMode: String = "media_projection",
    @SerialName("consent_confirmed") val consentConfirmed: Boolean = true
)

@Serializable
data class LiveCallStateDto(
    val id: String,
    val status: String,
    @SerialName("current_risk_state") val currentRiskState: String,
    @SerialName("latest_video_score") val latestVideoScore: Double? = null,
    @SerialName("latest_audio_score") val latestAudioScore: Double? = null,
    @SerialName("frames_evaluated") val framesEvaluated: Int = 0,
    @SerialName("last_analysis_at") val lastAnalysisAt: String? = null,
    @SerialName("supporting_indicators") val supportingIndicators: List<String> = emptyList()
)

interface VoxVerifyApiService {
    @POST("/api/livecall/sessions")
    suspend fun startSession(@Body body: StartSessionRequest): LiveCallStateDto

    @POST("/api/livecall/sessions/{id}/pause")
    suspend fun pauseSession(@Path("id") id: String): LiveCallStateDto

    @POST("/api/livecall/sessions/{id}/resume")
    suspend fun resumeSession(@Path("id") id: String): LiveCallStateDto

    @POST("/api/livecall/sessions/{id}/stop")
    suspend fun stopSession(@Path("id") id: String): LiveCallStateDto

    @retrofit2.http.Multipart
    @POST("/api/livecall/sessions/{id}/analyze-frame")
    suspend fun analyzeFrame(
        @Path("id") id: String,
        @Part file: MultipartBody.Part
    ): LiveCallStateDto
}

object VoxVerifyApiClient {
    fun buildClient(baseUrl: String, sessionTokenProvider: () -> String?): OkHttpClient {
        require(baseUrl.startsWith("https://") || baseUrl.startsWith("http://10.0.2.2")) {
            "Production API URL must use HTTPS."
        }
        return OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val token = sessionTokenProvider()
                val reqBuilder = chain.request().newBuilder()
                if (!token.isNullOrBlank()) {
                    reqBuilder.addHeader("Authorization", "Bearer $token")
                }
                chain.proceed(reqBuilder.build())
            }
            .build()
    }

    fun jpegPart(bytes: ByteArray): MultipartBody.Part {
        val body = bytes.toRequestBody("image/jpeg".toMediaType())
        return MultipartBody.Part.createFormData("file", "frame.jpg", body)
    }
}
