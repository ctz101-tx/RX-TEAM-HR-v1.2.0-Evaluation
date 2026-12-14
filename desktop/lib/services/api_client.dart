import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

class ApiClient {
  static const _baseKey = 'api_base_url';
  static const _tokenKey = 'access_token';
  static const _companyKey = 'active_company_id';
  Future<String> getBaseUrl() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_baseKey) ?? 'http://127.0.0.1:8000/api';
  }
  Future<void> setBaseUrl(String value) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_baseKey, value.trim().replaceAll(RegExp(r'/$'), ''));
  }
  Future<void> saveToken(String token) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_tokenKey, token);
  }
  Future<String?> getToken() async => (await SharedPreferences.getInstance()).getString(_tokenKey);
  Future<void> setActiveCompany(int id) async => (await SharedPreferences.getInstance()).setInt(_companyKey, id);
  Future<int?> getActiveCompany() async => (await SharedPreferences.getInstance()).getInt(_companyKey);
  Future<void> clearSession() async {
    final p = await SharedPreferences.getInstance();
    await p.remove(_tokenKey); await p.remove(_companyKey);
  }
  Future<Map<String, String>> _headers(String token, {bool json = false}) async {
    final h = <String, String>{'Authorization': 'Bearer $token', 'Accept': 'application/json'};
    if (json) h['Content-Type'] = 'application/json';
    final company = await getActiveCompany();
    if (company != null) h['X-Company-ID'] = '$company';
    return h;
  }
  dynamic _decode(http.Response response) {
    dynamic data;
    try { data = response.body.isEmpty ? {} : jsonDecode(response.body); }
    catch (_) { data = {'detail': response.body}; }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final message = data is Map ? (data['detail'] ?? data.values.first) : data;
      throw Exception('$message (${response.statusCode})');
    }
    return data;
  }
  Future<Map<String, dynamic>> login(String username, String password) async {
    final base = await getBaseUrl();
    final response = await http.post(Uri.parse('$base/auth/token/'), headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'username': username, 'password': password})).timeout(const Duration(seconds: 20));
    final data = _decode(response) as Map<String, dynamic>;
    await saveToken(data['access'] as String);
    return data;
  }
  Future<Map<String, dynamic>> getMe(String token) async => Map<String, dynamic>.from(await request('GET', '/me/', token));
  Future<dynamic> request(String method, String path, String token, {Map<String, dynamic>? body, Map<String, String>? query}) async {
    final base = await getBaseUrl();
    final uri = Uri.parse('$base$path').replace(queryParameters: query);
    final headers = await _headers(token, json: body != null);
    final payload = body == null ? null : jsonEncode(body);
    late http.Response response;
    switch (method) {
      case 'POST': response = await http.post(uri, headers: headers, body: payload).timeout(const Duration(seconds: 25)); break;
      case 'PATCH': response = await http.patch(uri, headers: headers, body: payload).timeout(const Duration(seconds: 25)); break;
      case 'DELETE': response = await http.delete(uri, headers: headers).timeout(const Duration(seconds: 25)); break;
      default: response = await http.get(uri, headers: headers).timeout(const Duration(seconds: 25));
    }
    return _decode(response);
  }
  Future<List<dynamic>> listCompanies(String token) async => await request('GET', '/companies/', token) as List<dynamic>;
  Future<void> chooseCompany(String token, int id) async {
    await request('POST', '/auth/active-company/', token, body: {'company_id': id});
    await setActiveCompany(id);
  }
}
