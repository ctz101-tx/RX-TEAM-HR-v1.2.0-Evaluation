import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:rx_team_hr/services/api_client.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  test('buildUri preserves the API path and joins endpoint slashes safely', () {
    final uri = ApiClient.buildUri(
      'https://rx-team-hr-v1-2-0-evaluation.onrender.com/api/',
      '/auth/token/',
    );

    expect(uri.toString(),
        'https://rx-team-hr-v1-2-0-evaluation.onrender.com/api/auth/token/');
  });

  test('login posts to the configured endpoint and retains JWTs in memory', () async {
    final api = ApiClient(
      client: MockClient((request) async {
        expect(request.method, 'POST');
        expect(request.url.path, '/api/auth/token/');
        expect(jsonDecode(request.body), {
          'username': 'employee',
          'password': 'never-logged',
        });
        return http.Response(
          jsonEncode({'access': 'access-test', 'refresh': 'refresh-test'}),
          200,
          headers: {'content-type': 'application/json'},
        );
      }),
    );

    final result = await api.login('employee', 'never-logged');

    expect(result['access'], 'access-test');
    final preferences = await SharedPreferences.getInstance();
    expect(preferences.getString('access_token'), isNull);
    expect(preferences.getString('refresh_token'), isNull);
    api.dispose();
  });

  test('tenant requests send the persisted company header', () async {
    final preferences = await SharedPreferences.getInstance();
    await preferences.setInt('active_company_id', 42);
    final api = ApiClient(
      client: MockClient((request) async {
        expect(request.headers['x-company-id'], '42');
        expect(request.headers['authorization'], 'Bearer access-test');
        return http.Response('[]', 200);
      }),
    );

    await api.request('GET', 'employees/', 'access-test');
    api.dispose();
  });

  test('health check reports a successful API response as connected', () async {
    final api = ApiClient(
      client: MockClient((request) async {
        expect(request.url.path, '/api/health/');
        return http.Response('{"status":"ok"}', 200);
      }),
    );

    await api.checkConnection();

    expect(api.connectionStatus.value, ConnectionStatus.connected);
    api.dispose();
  });

  test('unauthorized requests refresh once and replay with the rotated access token',
      () async {
    var requestCount = 0;
    final api = ApiClient(
      client: MockClient((request) async {
        requestCount++;
        if (request.url.path == '/api/auth/token/') {
          return http.Response(
            '{"access":"old-access","refresh":"old-refresh"}',
            200,
          );
        }
        if (request.url.path == '/api/auth/token/refresh/') {
          expect(request.headers['content-type'], contains('application/json'));
          expect(jsonDecode(request.body), {'refresh': 'old-refresh'});
          return http.Response(
            '{"access":"new-access","refresh":"new-refresh"}',
            200,
          );
        }
        if (request.headers['authorization'] == 'Bearer old-access') {
          return http.Response('{"detail":"expired"}', 401);
        }
        expect(request.headers['authorization'], 'Bearer new-access');
        return http.Response('{"user":"employee"}', 200);
      }),
    );

    await api.login('employee', 'password');
    final response = await api.request('GET', 'me/', 'old-access');

    expect(response, {'user': 'employee'});
    expect(requestCount, 4);
    api.dispose();
  });

  test('failed token refresh expires and clears the client session', () async {
    final api = ApiClient(
      client: MockClient((request) async {
        if (request.url.path == '/api/auth/token/') {
          return http.Response(
            '{"access":"access-test","refresh":"refresh-test"}',
            200,
          );
        }
        if (request.url.path == '/api/auth/token/refresh/') {
          return http.Response('{"detail":"expired"}', 401);
        }
        return http.Response('{"detail":"expired"}', 401);
      }),
    );

    await api.login('employee', 'password');
    await expectLater(
      api.request('GET', 'me/', 'access-test'),
      throwsA(isA<ApiException>()),
    );

    expect(api.sessionExpired.value, isTrue);
    final preferences = await SharedPreferences.getInstance();
    expect(preferences.getString('access_token'), isNull);
    api.dispose();
  });
}
