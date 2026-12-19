package com.ahilallevas.app.sources

import androidx.health.connect.client.records.ExerciseSessionRecord as E

/** Health Connect exercise type to the server's `manual.TIPOS` key (web/manual.py). Unknown types become «otra». */
object ExerciseTypes {
    private val MAP: Map<Int, String> = buildMap {
        for (t in intArrayOf(E.EXERCISE_TYPE_RUNNING, E.EXERCISE_TYPE_RUNNING_TREADMILL)) put(t, "correr")
        put(E.EXERCISE_TYPE_WALKING, "caminar")
        put(E.EXERCISE_TYPE_HIKING, "senderismo")
        for (t in intArrayOf(E.EXERCISE_TYPE_BIKING, E.EXERCISE_TYPE_BIKING_STATIONARY)) put(t, "bicicleta")
        for (t in intArrayOf(E.EXERCISE_TYPE_SWIMMING_POOL, E.EXERCISE_TYPE_SWIMMING_OPEN_WATER)) put(t, "natacion")
        put(E.EXERCISE_TYPE_ELLIPTICAL, "eliptica")
        put(E.EXERCISE_TYPE_YOGA, "yoga")
        for (t in intArrayOf(E.EXERCISE_TYPE_STRENGTH_TRAINING, E.EXERCISE_TYPE_WEIGHTLIFTING)) put(t, "gimnasio")
        put(E.EXERCISE_TYPE_HIGH_INTENSITY_INTERVAL_TRAINING, "crossfit")
        for (t in intArrayOf(
            E.EXERCISE_TYPE_BADMINTON, E.EXERCISE_TYPE_BASEBALL, E.EXERCISE_TYPE_BASKETBALL, E.EXERCISE_TYPE_FOOTBALL_AMERICAN,
            E.EXERCISE_TYPE_FOOTBALL_AUSTRALIAN, E.EXERCISE_TYPE_HANDBALL, E.EXERCISE_TYPE_RUGBY, E.EXERCISE_TYPE_SOCCER,
            E.EXERCISE_TYPE_SOFTBALL, E.EXERCISE_TYPE_SQUASH, E.EXERCISE_TYPE_TABLE_TENNIS, E.EXERCISE_TYPE_TENNIS,
            E.EXERCISE_TYPE_VOLLEYBALL, E.EXERCISE_TYPE_ICE_HOCKEY, E.EXERCISE_TYPE_CRICKET,
        )) put(t, "deporte")
    }

    fun typeKey(exerciseType: Int): String = MAP[exerciseType] ?: "otra"
}
