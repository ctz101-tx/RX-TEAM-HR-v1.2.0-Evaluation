import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

enum ConnectionStatus {
  connecting,
  connected,
  serverUnavailable,
  internetUnavailable,
}

enum ApiErrorKind {
  badRequest,
  invalidCredentials,
  unauthorized,
  forbidden,
  notFound,
  rateLimited,
  server,
  network,
  timeout,
  invalidResponse,
}

class ApiException implements Exception {
  const ApiException(this.kind, this.message, {this.statusCode});

  final ApiErrorKind kind;
  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class ApiClient {
  static const String productionBaseUrl =
      'https://rx-team-hr-v1-2-0-evaluation.onrender.com/api';

  static const String _baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: productionBaseUrl,
  );

  static const String _companyKey = 'active_company_id';

  static const Duration _requestTimeout = Duration(seconds: 20);
  static const Duration _healthTimeout = Duration(seconds: 8);

  ApiClient({String? baseUrl, http.Client? client})
      : _configuredBaseUrl = baseUrl ?? _baseUrl,
        _client = client ?? http.Client() {
    _validatedBaseUri(_configuredBaseUrl);
  }

  final String _configuredBaseUrl;
  final http.Client _client;

  final ValueNotifier<ConnectionStatus> connectionStatus =
      ValueNotifier(ConnectionStatus.connecting);

  final ValueNotifier<bool> sessionExpired = ValueNotifier(false);

  String? _accessToken;
  String? _refreshToken;

  Future<void>? _refreshFuture;
  bool _disposed = false;

  static Uri buildUri(
    String baseUrl,
    String endpoint, {
    Map<String, String>? query,
  }) {
    final base = _validatedBaseUri(baseUrl);

    final relativePath =
        endpoint.replaceFirst(RegExp(r'^/+'), '');

    final basePath =
        base.path.replaceAll(RegExp(r'/+$'), '');

    final path = '$basePath/$relativePath';

    return base.replace(
      path: path,
      queryParameters: query,
      fragment: '',
    );
  }

  static Uri _validatedBaseUri(String value) {
    final uri = Uri.tryParse(value.trim());

    if (uri == null ||
        !uri.hasAuthority ||
        uri.host.isEmpty ||
        uri.userInfo.isNotEmpty ||
        uri.hasQuery ||
        uri.hasFragment ||
        (uri.scheme != 'https' &&
            !(kDebugMode && uri.scheme == 'http'))) {
      throw ArgumentError.value(
        value,
        'baseUrl',
        'API endpoint must be an HTTPS URL.',
      );
    }

    return uri;
  }

  Future<int?> getActiveCompany() async =>
      (await SharedPreferences.getInstance()).getInt(_companyKey);

  Future<void> setActiveCompany(int id) async {
    await (await SharedPreferences.getInstance())
        .setInt(_companyKey, id);
  }

  Future<void> clearSession() async {
    _accessToken = null;
    _refreshToken = null;

    final preferences = await SharedPreferences.getInstance();

    await preferences.remove('access_token');
    await preferences.remove('refresh_token');
    await preferences.remove(_companyKey);
  }

  Future<void> logout() async {
    final refreshToken = _refreshToken;

    try {
      if (refreshToken != null) {
        await _send(
          'POST',
          'auth/token/logout/',
          body: {'refresh': refreshToken},
          timeout: _requestTimeout,
        );
      }
    } finally {
      await clearSession();
    }
  }

  Future<void> checkConnection() async {
    if (_disposed) return;

    connectionStatus.value = ConnectionStatus.connecting;

    for (var attempt = 0; attempt < 2; attempt++) {
      try {
        final response = await _client
            .get(buildUri(_configuredBaseUrl, 'health/'))
            .timeout(_healthTimeout);

        final health = response.body.isEmpty
            ? null
            : jsonDecode(response.body);

        if (_disposed) return;

        connectionStatus.value =
            response.statusCode == 200 &&
                    health is Map<String, dynamic> &&
                    health['status'] == 'ok'
                ? ConnectionStatus.connected
                : ConnectionStatus.serverUnavailable;

        return;
      } on TimeoutException {
        if (_disposed) return;

        if (attempt == 1) {
          connectionStatus.value =
              ConnectionStatus.internetUnavailable;
          return;
        }
      } on http.ClientException {
        if (_disposed) return;

        if (attempt == 1) {
          connectionStatus.value =
              ConnectionStatus.internetUnavailable;
          return;
        }
      } catch (_) {
        if (_disposed) return;

        connectionStatus.value =
            ConnectionStatus.serverUnavailable;
        return;
      }

      await Future<void>.delayed(
        const Duration(milliseconds: 300),
      );
    }
  }

  // LOGIN
  Future<Map<String, dynamic>> login(
    String username,
    String password,
  ) async {
    _accessToken = null;
    _refreshToken = null;

    sessionExpired.value = false;

    late final dynamic data;

    try {
      data = await _send(
        'POST',
        'auth/token/',
        body: {
          'username': username,
          'password': password,
        },
        timeout: _requestTimeout,
      );
    } on ApiException catch (error) {
      if (error.statusCode == 401) {
        throw const ApiException(
          ApiErrorKind.invalidCredentials,
          'Invalid username or password.',
          statusCode: 401,
        );
      }

      rethrow;
    }

    if (data is! Map<String, dynamic> ||
        data['access'] is! String ||
        data['refresh'] is! String) {
      throw const ApiException(
        ApiErrorKind.invalidResponse,
        'The server returned an invalid sign-in response.',
      );
    }

    _accessToken = data['access'] as String;
    _refreshToken = data['refresh'] as String;

    return data;
  }

  Future<Map<String, dynamic>> getMe(String token) async {
    return Map<String, dynamic>.from(
      await request('GET', 'me/', token) as Map,
    );
  }

  Future<dynamic> request(
    String method,
    String path,
    String token, {
    Map<String, dynamic>? body,
    Map<String, String>? query,
  }) async {
    final normalizedMethod = method.toUpperCase();

    if (!const {'GET', 'POST', 'PATCH', 'DELETE'}
        .contains(normalizedMethod)) {
      throw ArgumentError.value(
        method,
        'method',
        'Unsupported HTTP method.',
      );
    }

    final uri = buildUri(
      _configuredBaseUrl,
      path,
      query: query,
    );

    var response = await _sendRequest(
      normalizedMethod,
      uri,
      token: _accessToken ?? token,
      body: body,
    );

    if (response.statusCode == 401 &&
        _refreshToken != null) {
      await _refreshAccessToken();

      response = await _sendRequest(
        normalizedMethod,
        uri,
        token: _accessToken,
        body: body,
      );
    }

    if (response.statusCode == 401) {
      await _expireSession();

      throw const ApiException(
        ApiErrorKind.unauthorized,
        'Your session has expired. Please sign in again.',
        statusCode: 401,
      );
    }

    return _decode(response);
  }

  Future<List<dynamic>> listCompanies(String token) async {
    return await request(
      'GET',
      'companies/',
      token,
    ) as List<dynamic>;
  }

  Future<void> chooseCompany(
    String token,
    int id,
  ) async {
    await request(
      'POST',
      'auth/active-company/',
      token,
      body: {'company_id': id},
    );

    await setActiveCompany(id);
  }

  Future<void> _refreshAccessToken() {
    final pendingRefresh = _refreshFuture;

    if (pendingRefresh != null) {
      return pendingRefresh;
    }

    final refreshToken = _refreshToken;

    if (refreshToken == null) {
      return Future<void>.value();
    }

    final refresh = _performRefresh(refreshToken);

    _refreshFuture = refresh;

    return refresh.whenComplete(() {
      if (identical(_refreshFuture, refresh)) {
        _refreshFuture = null;
      }
    });
  }

  Future<void> _performRefresh(String refreshToken) async {
    try {
      final data = await _send(
        'POST',
        'auth/token/refresh/',
        body: {'refresh': refreshToken},
        timeout: _requestTimeout,
      );

      if (data is! Map<String, dynamic> ||
          data['access'] is! String) {
        throw const ApiException(
          ApiErrorKind.invalidResponse,
          'The server returned an invalid session response.',
        );
      }

      _accessToken = data['access'] as String;

      if (data['refresh'] is String) {
        _refreshToken = data['refresh'] as String;
      }
    } on ApiException catch (error) {
      if (error.statusCode == 400 ||
          error.statusCode == 401) {
        await _expireSession();

        throw const ApiException(
          ApiErrorKind.unauthorized,
          'Your session has expired. Please sign in again.',
        );
      }

      rethrow;
    }
  }

  Future<void> _expireSession() async {
    await clearSession();
    sessionExpired.value = true;
  }

  Future<dynamic> _send(
    String method,
    String endpoint, {
    Map<String, dynamic>? body,
    Duration timeout = _requestTimeout,
  }) async {
    final response = await _sendRequest(
      method,
      buildUri(_configuredBaseUrl, endpoint),
      body: body,
    ).timeout(timeout);

    return _decode(response);
  }

  Future<http.Response> _sendRequest(
    String method,
    Uri uri, {
    String? token,
    Map<String, dynamic>? body,
  }) async {
    final headers = <String, String>{
      'Accept': 'application/json',
    };

    if (body != null) {
      headers['Content-Type'] = 'application/json';
    }

    if (token != null) {
      headers['Authorization'] = 'Bearer $token';
    }

    final companyId = await getActiveCompany();

    final path = uri.path.toLowerCase();

    final isAuthEndpoint =
        path.contains('/auth/token/') ||
        path.contains('/auth/password/change/');

    if (token != null &&
        companyId != null &&
        !isAuthEndpoint) {
      headers['X-Company-ID'] = companyId.toString();
    }

    try {
      return await switch (method) {
        'POST' => _client.post(
            uri,
            headers: headers,
            body: body == null ? null : jsonEncode(body),
          ),
        'PATCH' => _client.patch(
            uri,
            headers: headers,
            body: body == null ? null : jsonEncode(body),
          ),
        'DELETE' => _client.delete(
            uri,
            headers: headers,
          ),
        _ => _client.get(
            uri,
            headers: headers,
          ),
      }.timeout(_requestTimeout);
    } on TimeoutException {
      throw const ApiException(
        ApiErrorKind.timeout,
        'The request timed out. Please try again.',
      );
    } on http.ClientException {
      throw const ApiException(
        ApiErrorKind.network,
        'Unable to reach the service. Check your internet connection.',
      );
    }
  }

  // IMPROVED RESPONSE DECODER
  dynamic _decode(http.Response response) {
    dynamic data;

    final contentType =
        response.headers['content-type']?.toLowerCase() ?? '';

    try {
      if (response.body.isEmpty) {
        data = <String, dynamic>{};
      } else if (contentType.contains('application/json') ||
          contentType.contains('+json')) {
        data = jsonDecode(response.body);
      } else {
        throw ApiException(
          ApiErrorKind.invalidResponse,
          'The server returned a non-JSON response. '
              'HTTP ${response.statusCode}.',
          statusCode: response.statusCode,
        );
      }
    } on FormatException {
      throw ApiException(
        ApiErrorKind.invalidResponse,
        'Invalid JSON response. HTTP ${response.statusCode}.',
        statusCode: response.statusCode,
      );
    }

    if (response.statusCode < 200 ||
        response.statusCode >= 300) {
      final kind = switch (response.statusCode) {
        400 => ApiErrorKind.badRequest,
        401 => ApiErrorKind.unauthorized,
        403 => ApiErrorKind.forbidden,
        404 => ApiErrorKind.notFound,
        429 => ApiErrorKind.rateLimited,
        >= 500 => ApiErrorKind.server,
        _ => ApiErrorKind.server,
      };

      final message = switch (response.statusCode) {
        400 => 'Invalid request. Check the submitted information.',
        401 => 'Invalid username or password.',
        403 => 'Access forbidden.',
        404 => 'Login endpoint not found.',
        429 => 'Too many requests. Try again later.',
        >= 500 => 'Server error. Please try again later.',
        _ => 'Request failed. HTTP ${response.statusCode}.',
      };

      throw ApiException(
        kind,
        message,
        statusCode: response.statusCode,
      );
    }

    return data;
  }

  void dispose() {
    _disposed = true;

    _client.close();

    connectionStatus.dispose();
    sessionExpired.dispose();
  }
}
