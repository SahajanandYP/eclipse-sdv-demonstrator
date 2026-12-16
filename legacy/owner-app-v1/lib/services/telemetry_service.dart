import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import '../models/vehicle_telemetry.dart';

enum ConnectionStatus { disconnected, connecting, connected, error }

class TelemetryService extends ChangeNotifier {
  static const String defaultHost = '192.0.2.193';
  static const int defaultPort = 8000;
  static const String prefServerKey = 'sdv_server_url';

  String _serverUrl = 'ws://$defaultHost:$defaultPort/ws/telemetry';
  String _httpBaseUrl = 'http://$defaultHost:$defaultPort';
  String _selectedVehicleId = 'APM-DBW-01';
  List<String> _availableVehicles = ['APM-DBW-01'];

  ConnectionStatus _status = ConnectionStatus.disconnected;
  String _statusMessage = 'Disconnected';
  VehicleTelemetry _currentTelemetry = VehicleTelemetry.empty('APM-DBW-01');
  final List<double> _speedHistory = List.filled(30, 0.0);

  WebSocketChannel? _channel;
  StreamSubscription? _subscription;
  Timer? _reconnectTimer;
  Timer? _pollTimer;
  int _reconnectAttempts = 0;
  bool _isDisposed = false;

  String get serverUrl => _serverUrl;
  String get httpBaseUrl => _httpBaseUrl;
  String get selectedVehicleId => _selectedVehicleId;
  List<String> get availableVehicles => _availableVehicles;
  ConnectionStatus get status => _status;
  String get statusMessage => _statusMessage;
  VehicleTelemetry get currentTelemetry => _currentTelemetry;
  List<double> get speedHistory => List.unmodifiable(_speedHistory);

  TelemetryService() {
    _loadPreferences();
  }

  Future<void> _loadPreferences() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedUrl = prefs.getString(prefServerKey);
      if (savedUrl != null && savedUrl.isNotEmpty) {
        updateServerUrl(savedUrl);
      } else {
        connect();
      }
    } catch (_) {
      connect();
    }
  }

  void updateServerUrl(String newUrl) async {
    _serverUrl = newUrl.trim();
    // Derive HTTP URL
    if (_serverUrl.startsWith('ws://')) {
      _httpBaseUrl = _serverUrl.replaceFirst('ws://', 'http://').replaceAll('/ws/telemetry', '');
    } else if (_serverUrl.startsWith('wss://')) {
      _httpBaseUrl = _serverUrl.replaceFirst('wss://', 'https://').replaceAll('/ws/telemetry', '');
    }

    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(prefServerKey, _serverUrl);
    } catch (_) {}

    disconnect();
    connect();
  }

  void selectVehicle(String vehicleId) {
    if (_selectedVehicleId != vehicleId) {
      _selectedVehicleId = vehicleId;
      _currentTelemetry = VehicleTelemetry.empty(vehicleId);
      _speedHistory.fillRange(0, _speedHistory.length, 0.0);
      notifyListeners();
      fetchLatestTelemetry();
    }
  }

  Future<void> fetchVehicleList() async {
    try {
      final res = await http.get(Uri.parse('$_httpBaseUrl/api/v1/vehicles')).timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body);
        if (data is Map && data.containsKey('vehicles')) {
          final list = (data['vehicles'] as List)
              .map((v) => v['vehicle_id'].toString())
              .toList();
          if (list.isNotEmpty) {
            _availableVehicles = list;
            if (!_availableVehicles.contains(_selectedVehicleId)) {
              _selectedVehicleId = _availableVehicles.first;
            }
            notifyListeners();
          }
        }
      }
    } catch (_) {}
  }

  Future<void> fetchLatestTelemetry() async {
    try {
      final res = await http.get(Uri.parse('$_httpBaseUrl/api/v1/telemetry/latest?vehicle_id=$_selectedVehicleId')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body);
        _handleIncomingPayload(data);
      }
    } catch (_) {}
  }

  void connect() {
    if (_status == ConnectionStatus.connected || _status == ConnectionStatus.connecting) {
      return;
    }

    _status = ConnectionStatus.connecting;
    _statusMessage = 'Connecting to $_serverUrl...';
    notifyListeners();

    fetchVehicleList();

    try {
      final uri = Uri.parse(_serverUrl);
      _channel = WebSocketChannel.connect(uri);

      _subscription = _channel!.stream.listen(
        (message) {
          _status = ConnectionStatus.connected;
          _statusMessage = 'Live Connected';
          _reconnectAttempts = 0;
          try {
            final data = jsonDecode(message.toString());
            _handleIncomingPayload(data);
          } catch (e) {
            debugPrint('Error parsing telemetry JSON: $e');
          }
        },
        onError: (error) {
          _handleDisconnect('Connection Error: $error');
        },
        onDone: () {
          _handleDisconnect('Connection Closed');
        },
        cancelOnError: true,
      );
    } catch (e) {
      _handleDisconnect('Failed to connect: $e');
    }

    // Polling fallback timer
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(const Duration(seconds: 3), (timer) {
      if (_status != ConnectionStatus.connected) {
        fetchLatestTelemetry();
      }
    });
  }

  void _handleIncomingPayload(dynamic data) {
    if (data is Map<String, dynamic>) {
      // Check if message is for our vehicle or broadcast
      final vid = data['vehicle_id']?.toString() ?? 'APM-DBW-01';
      if (!_availableVehicles.contains(vid)) {
        _availableVehicles.add(vid);
      }

      if (vid == _selectedVehicleId) {
        _currentTelemetry = VehicleTelemetry.fromJson(data);
        _speedHistory.removeAt(0);
        _speedHistory.add(_currentTelemetry.speed);
        notifyListeners();
      }
    }
  }

  void _handleDisconnect(String reason) {
    _status = ConnectionStatus.disconnected;
    _statusMessage = reason;
    _subscription?.cancel();
    _subscription = null;
    _channel = null;
    notifyListeners();

    if (!_isDisposed) {
      _scheduleReconnect();
    }
  }

  void _scheduleReconnect() {
    _reconnectTimer?.cancel();
    _reconnectAttempts++;
    final delaySeconds = (_reconnectAttempts < 5) ? 2 : 5;
    _statusMessage = 'Reconnecting in ${delaySeconds}s (attempt $_reconnectAttempts)...';
    notifyListeners();

    _reconnectTimer = Timer(Duration(seconds: delaySeconds), () {
      if (!_isDisposed) {
        connect();
      }
    });
  }

  void disconnect() {
    _reconnectTimer?.cancel();
    _pollTimer?.cancel();
    _subscription?.cancel();
    _channel?.sink.close();
    _channel = null;
    _subscription = null;
    _status = ConnectionStatus.disconnected;
    _statusMessage = 'Disconnected';
    notifyListeners();
  }

  @override
  void dispose() {
    _isDisposed = true;
    disconnect();
    super.dispose();
  }
}
