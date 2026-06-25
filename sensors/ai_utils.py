import numpy as np
import pywt
import tensorflow as tf
from tensorflow.keras import layers, models
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

import os
from django.conf import settings
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Conv1D, MaxPooling1D, LSTM, Dense, Flatten, Dropout
from tensorflow.keras.optimizers import Adam

MODEL_PATH = os.path.join(settings.BASE_DIR, "models", "cnn_lstm_motor_model.h5")

# -----------------------------------------------
# 1️⃣ Preprocessing: Wavelet scalogram generation
# -----------------------------------------------
def generate_scalogram(signal, wavelet="morl", scales=np.arange(1, 64)):
    """
    Generate a time-frequency representation (scalogram) for a signal.
    """
    coefficients, _ = pywt.cwt(signal, scales, wavelet)
    power = np.abs(coefficients)
    return power

# -----------------------------------------------
# 2️⃣ CNN–LSTM Model
# -----------------------------------------------
def build_cnn_lstm_model(input_shape, num_classes=4):
    """
    Hybrid CNN-LSTM model for fault detection and prediction.
    """
    inputs = layers.Input(shape=input_shape)

    # CNN for spatial/frequency feature extraction
    x = layers.Conv2D(32, (3, 3), activation='relu', padding='same')(inputs)
    x = layers.MaxPooling2D((2, 2))(x)
    x = layers.Conv2D(64, (3, 3), activation='relu', padding='same')(x)
    x = layers.MaxPooling2D((2, 2))(x)
    x = layers.Flatten()(x)
    x = layers.Dense(128, activation='relu')(x)
    x = layers.Dropout(0.3)(x)

    # reshape for LSTM (batch, timesteps, features)
    x = layers.Reshape((1, 128))(x)
    x = layers.LSTM(64, return_sequences=False)(x)
    x = layers.Dense(64, activation='relu')(x)

    # Two outputs:
    fault_class = layers.Dense(num_classes, activation='softmax', name="fault_class")(x)
    fault_risk = layers.Dense(1, activation='sigmoid', name="fault_risk")(x)

    model = models.Model(inputs=inputs, outputs=[fault_class, fault_risk])
    model.compile(
        optimizer='adam',
        loss={'fault_class': 'categorical_crossentropy', 'fault_risk': 'binary_crossentropy'},
        metrics={'fault_class': 'accuracy', 'fault_risk': 'mse'}
    )
    return model

# -----------------------------------------------
# 3️⃣ Training Procedure
# -----------------------------------------------
def train_cnn_lstm(currents_R, currents_Y, currents_B, labels):
    """
    Train hybrid CNN-LSTM model on three-phase data.
    Each input is an array of current readings.
    """
    # Generate scalograms per phase
    scalograms = []
    for r, y, b in zip(currents_R, currents_Y, currents_B):
        scalogram_r = generate_scalogram(r)
        scalogram_y = generate_scalogram(y)
        scalogram_b = generate_scalogram(b)

        # Stack to form a 3-channel image (R,Y,B)
        combined = np.stack([scalogram_r, scalogram_y, scalogram_b], axis=-1)
        scalograms.append(combined)

    X = np.array(scalograms)
    y = np.array(labels)

    # Normalize inputs
    X = X / np.max(X)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = build_cnn_lstm_model(input_shape=X.shape[1:], num_classes=y.shape[1])
    history = model.fit(
        X_train,
        {"fault_class": y_train, "fault_risk": np.random.rand(len(y_train), 1)},
        epochs=10,
        batch_size=8,
        validation_data=(X_test, {"fault_class": y_test, "fault_risk": np.random.rand(len(y_test), 1)}),
        verbose=1
    )

    model.save("cnn_lstm_motor_model.h5")
    return model, history

# -----------------------------------------------
# 4️⃣ Real-time Inference
# -----------------------------------------------
def predict_motor_state(currents_R, currents_Y, currents_B):
    #model = tf.keras.models.load_model("cnn_lstm_motor_model.h5")
    model_path = settings.MODEL_PATH
    if not os.path.exists(model_path):
        # Fallback: create an untrained placeholder model
        print(f"⚠️ Model not found at {model_path}, creating a new one temporarily.")
        model = build_cnn_lstm_model(input_shape=(63, 500, 3), num_classes=4)
        return {"fault_class": "Unknown (Model not trained)", "fault_risk": 0.0}

    model = tf.keras.models.load_model(model_path)

    scalogram_r = generate_scalogram(currents_R)
    scalogram_y = generate_scalogram(currents_Y)
    scalogram_b = generate_scalogram(currents_B)
    combined = np.stack([scalogram_r, scalogram_y, scalogram_b], axis=-1)
    X = np.expand_dims(combined / np.max(combined), axis=0)

    fault_class, fault_risk = model.predict(X)
    fault_labels = ["Normal", "Single Phase Fault", "Three Phase Fault", "Overcurrent"]
    result = {
        "fault_class": fault_labels[np.argmax(fault_class)],
        "fault_risk": float(fault_risk[0][0])
    }
    return result

