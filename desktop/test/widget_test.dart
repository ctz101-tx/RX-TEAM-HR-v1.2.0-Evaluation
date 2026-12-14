import 'package:flutter_test/flutter_test.dart';
import 'package:rx_team_hr/app.dart';
void main() {
  testWidgets('login screen renders branding', (tester) async {
    await tester.pumpWidget(const RxTeamHrApp());
    expect(find.text('RX-TEAM HR'), findsOneWidget);
  });
}
