import { StatusBar } from 'expo-status-bar';
// <StatusBar style="auto" />
import React from 'react';
import { SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import { usePositioning } from './Indoor-Positioning-App/hooks/usePositioning';
import MapDisplay from './Indoor-Positioning-App/components/MapDisplay';
import * as Animatable from 'react-native-animatable';

export default function PositioningScreen() {
  // Hook que ejecuta toda la lógica de fusión (PDR, BLE, Flask/AFEKF)
  const { position, status, debug_fp_x, debug_fp_y, debug_fp_error, accuracy } = usePositioning();
  
  const formattedAccuracy = accuracy.toFixed(2);
  const isAccurate = accuracy < 1.0; // Métrica de éxito: menor a 1 metro

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.scrollContent}>
        
        <Text style={styles.title}>Sistema de Posicionamiento Indoor (IPS)</Text>
        
        {/* Mapa de Visualización */}
        <MapDisplay 
          fusedPosition={position}
          accuracy={accuracy}
        />

        {/* Panel de Estado y Métricas */}
        <View style={styles.metricsContainer}>
          <Text style={styles.statusText}>Estado: {status}</Text>
          
          <Animatable.Text 
            animation="pulse" 
            easing="ease-out" 
            iterationCount="infinite" 
            style={[styles.accuracyLabel, isAccurate ? styles.accurate : styles.inaccurate]}
          >
            Precisión Fusionada (RMSE): {formattedAccuracy} m 
          </Animatable.Text>

          <View style={styles.dataRow}>
            <Text>Posición Fusionada (X, Y): </Text>
            <Text style={styles.dataValue}>({position.x.toFixed(2)}, {position.y.toFixed(2)})</Text>
          </View>
          
          <View style={styles.dataRow}>
            <Text>Estimación XGBoost (FP Error): </Text>
            <Text style={styles.dataValue}>
              ({debug_fp_x.toFixed(2)}, {debug_fp_y.toFixed(2)}) / Error: {debug_fp_error.toFixed(2)} m
            </Text>
          </View>

        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: '#fff',
  },
  scrollContent: {
    alignItems: 'center',
    paddingVertical: 20,
  },
  title: {
    fontSize: 24,
    fontWeight: 'bold',
    marginBottom: 20,
  },
  metricsContainer: {
    marginTop: 20,
    width: '90%',
    padding: 15,
    backgroundColor: '#f9f9f9',
    borderRadius: 10,
  },
  statusText: {
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 10,
    color: '#007AFF',
  },
  dataRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  dataValue: {
    fontWeight: 'bold',
  },
  accuracyLabel: {
    fontSize: 18,
    fontWeight: '800',
    textAlign: 'center',
    paddingVertical: 8,
    borderRadius: 5,
    marginVertical: 10,
  },
  accurate: {
    backgroundColor: '#d4edda',
    color: '#155724',
  },
  inaccurate: {
    backgroundColor: '#f8d7da',
    color: '#721c24',
  },
});