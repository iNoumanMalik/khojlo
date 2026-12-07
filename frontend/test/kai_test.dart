import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:khojlo/core/models/kai.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/chat/presentation/messages_screen.dart';
import 'package:khojlo/features/kai/data/kai_repository.dart';
import 'package:khojlo/features/kai/presentation/kai_screen.dart';
import 'package:khojlo/core/widgets/widgets.dart';
import 'package:material_ui/material_ui.dart';

import 'chat_test.dart' show FakeChat, FakeRealtime, makeContainer;

Map<String, dynamic> cardJson(int id, String name) => {
      'id': id,
      'name': name,
      'tone': 'emerald',
      'category_name': 'Cafés',
      'rating': 4.6,
      'review_count': 12,
      'price_level': r'$$',
    };

Map<String, dynamic> msgJson(int id, String role, String text,
        {List<Map<String, dynamic>> cards = const [], int? feedback, bool fallback = false}) =>
    {
      'id': id,
      'role': role,
      'text': text,
      'cards': cards,
      'feedback': feedback,
      'is_fallback': fallback,
      'created_at': '2026-12-06T10:00:00Z',
    };

class FakeKaiRepo extends KaiRepository {
  FakeKaiRepo({this.existing, this.reply, this.fail}) : super(Dio());

  Map<String, dynamic>? existing;
  Map<String, dynamic>? reply;

  /// Throws this on the next ask.
  DioException? fail;

  final asked = <({String text, int? conversationId, int? businessId})>[];
  final feedback = <(int, int?)>[];
  final latestFor = <int?>[];
  final cleared = <int>[];

  @override
  Future<KaiConversation> latest({int? businessId}) async {
    latestFor.add(businessId);
    return KaiConversation.fromJson(existing ?? {'id': null, 'messages': []});
  }

  @override
  Future<KaiReply> ask(String text,
      {int? conversationId, int? businessId, double? lat, double? lng}) async {
    asked.add((text: text, conversationId: conversationId, businessId: businessId));
    final error = fail;
    if (error != null) {
      fail = null;
      throw error;
    }
    return KaiReply.fromJson({
      'conversation_id': 5,
      'message': reply ??
          msgJson(20, 'assistant', 'Try Brew & Bloom.', cards: [cardJson(7, 'Brew & Bloom')]),
    });
  }

  @override
  Future<void> setFeedback(int messageId, int? value) async => feedback.add((messageId, value));

  @override
  Future<void> clear(int conversationId) async => cleared.add(conversationId);
}

DioException httpError(int code, String detail) => DioException(
      requestOptions: RequestOptions(path: '/kai/messages'),
      response: Response(
          requestOptions: RequestOptions(path: '/kai/messages'),
          statusCode: code,
          data: {'detail': detail}),
      type: DioExceptionType.badResponse,
    );

Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 6; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}

Future<void> pumpKai(WidgetTester tester, FakeKaiRepo repo, {int? businessId}) async {
  tester.view.physicalSize = const Size(1440, 2600);
  tester.view.devicePixelRatio = 3.0;
  addTearDown(tester.view.reset);
  final router = GoRouter(routes: [
    GoRoute(path: '/', builder: (_, __) => KaiScreen(businessId: businessId, animateOrb: false)),
    GoRoute(path: '/business/:id', builder: (_, s) => Text('business ${s.pathParameters['id']}')),
  ]);
  await tester.pumpWidget(ProviderScope(
    overrides: [kaiRepositoryProvider.overrideWithValue(repo)],
    child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
  ));
  await settle(tester);
}

Future<void> ask(WidgetTester tester, String text) async {
  await tester.enterText(find.byKey(const Key('kai-input')), text);
  await tester.tap(find.byKey(const Key('kai-send')));
  await settle(tester);
}

void main() {
  group('models', () {
    test('a reply parses its text and real cards', () {
      final reply = KaiReply.fromJson({
        'conversation_id': 3,
        'message': msgJson(9, 'assistant', 'Hi', cards: [cardJson(7, 'Brew & Bloom')]),
      });
      expect(reply.conversationId, 3);
      expect(reply.message.isMine, isFalse);
      expect(reply.message.cards.single.name, 'Brew & Bloom');
    });

    test('an empty conversation has no id', () {
      final c = KaiConversation.fromJson({'id': null, 'messages': []});
      expect(c.id, isNull);
      expect(c.messages, isEmpty);
    });
  });

  group('Kai screen', () {
    testWidgets('shows suggestions, then the question, the reply and its card', (tester) async {
      final repo = FakeKaiRepo();
      await pumpKai(tester, repo);
      expect(find.text('A quiet café open now'), findsOneWidget);

      await ask(tester, 'coffee');
      expect(find.text('coffee'), findsOneWidget);
      expect(find.text('Try Brew & Bloom.'), findsOneWidget);
      expect(find.text('Brew & Bloom'), findsOneWidget); // the real card
      expect(find.text('A quiet café open now'), findsNothing);
      expect(repo.asked.single.text, 'coffee');
      expect(repo.asked.single.businessId, isNull);

      await tester.tap(find.text('Brew & Bloom'));
      await settle(tester);
      expect(find.text('business 7'), findsOneWidget);
    });

    testWidgets('a suggestion chip sends its text', (tester) async {
      final repo = FakeKaiRepo();
      await pumpKai(tester, repo);
      await tester.tap(find.text('Places with an offer'));
      await settle(tester);
      expect(repo.asked.single.text, 'Places with an offer');
    });

    testWidgets('opened from a business page, the chat is about that place', (tester) async {
      final repo = FakeKaiRepo();
      await pumpKai(tester, repo, businessId: 7);
      expect(repo.latestFor, [7]);
      expect(find.text('Asking about this place'), findsOneWidget);
      expect(find.text('What’s the price range?'), findsOneWidget);
      await ask(tester, 'is it cheap?');
      expect(repo.asked.single.businessId, 7);
    });

    testWidgets('an earlier chat is shown and continued', (tester) async {
      final repo = FakeKaiRepo(existing: {
        'id': 5,
        'messages': [msgJson(1, 'user', 'tailors'), msgJson(2, 'assistant', 'Try Zilli.')],
      });
      await pumpKai(tester, repo);
      expect(find.text('tailors'), findsOneWidget);
      expect(find.text('Try Zilli.'), findsOneWidget);
      await ask(tester, 'and cheaper?');
      expect(repo.asked.single.conversationId, 5);
    });

    testWidgets('the server limit shows a message and locks the composer', (tester) async {
      final repo = FakeKaiRepo(
          fail: httpError(429, 'You\'ve reached Kai\'s limit for this hour. Please try again later.'));
      await pumpKai(tester, repo);
      await ask(tester, 'coffee');
      expect(find.byKey(const Key('kai-error')), findsOneWidget);
      expect(find.textContaining('limit for this hour'), findsOneWidget);
      expect(find.text('Kai’s limit reached for now'), findsOneWidget);
      expect(find.widgetWithText(ChatBubble, 'coffee'), findsNothing); // no unanswered bubble
    });

    testWidgets('offline says Kai needs the internet, and the text comes back', (tester) async {
      final repo = FakeKaiRepo(
          fail: DioException(
              requestOptions: RequestOptions(path: '/kai/messages'),
              type: DioExceptionType.connectionError));
      await pumpKai(tester, repo);
      await ask(tester, 'coffee');
      expect(find.textContaining('needs an internet connection'), findsOneWidget);
      final field = tester.widget<TextField>(find.byKey(const Key('kai-input')));
      expect(field.controller!.text, 'coffee');
    });

    testWidgets('a server crash (500) shows a friendly line, not Dio\'s technical text',
        (tester) async {
      final repo = FakeKaiRepo(
          fail: DioException(
              requestOptions: RequestOptions(path: '/kai/messages'),
              response: Response(
                  requestOptions: RequestOptions(path: '/kai/messages'), statusCode: 500),
              type: DioExceptionType.badResponse));
      await pumpKai(tester, repo);
      await ask(tester, 'coffee');
      expect(find.text('Kai ran into a problem. Please try again in a moment.'), findsOneWidget);
      expect(find.textContaining('RequestOptions'), findsNothing);
    });

    testWidgets('"not set up" (503) is shown as the server wrote it', (tester) async {
      final repo = FakeKaiRepo(fail: httpError(503, 'Kai isn\'t set up yet.'));
      await pumpKai(tester, repo);
      await ask(tester, 'coffee');
      expect(find.text('Kai isn\'t set up yet.'), findsOneWidget);
    });

    testWidgets('a fallback reply has no thumbs; a normal one does and they toggle', (tester) async {
      final repo = FakeKaiRepo(existing: {
        'id': 5,
        'messages': [
          msgJson(2, 'assistant', 'Normal answer.'),
          msgJson(3, 'assistant', 'I couldn\'t put together a reliable answer.', fallback: true),
        ],
      });
      await pumpKai(tester, repo);
      expect(find.byTooltip('Helpful'), findsOneWidget);
      await tester.tap(find.byTooltip('Helpful'));
      await settle(tester);
      expect(repo.feedback, [(2, 1)]);
      await tester.tap(find.byTooltip('Helpful'));
      await settle(tester);
      expect(repo.feedback.last, (2, null));
    });

    testWidgets('Clear deletes the chat after confirming', (tester) async {
      final repo = FakeKaiRepo(existing: {
        'id': 5,
        'messages': [msgJson(1, 'user', 'tailors'), msgJson(2, 'assistant', 'Try Zilli.')],
      });
      await pumpKai(tester, repo);
      await tester.tap(find.byIcon(Icons.delete_outline_rounded));
      await settle(tester);
      expect(find.text('Clear this chat?'), findsOneWidget);
      await tester.tap(find.text('Clear'));
      await settle(tester);
      expect(repo.cleared, [5]);
      expect(find.text('tailors'), findsNothing);
      expect(find.text('A quiet café open now'), findsOneWidget);
    });

    testWidgets('the input is capped at 500 characters', (tester) async {
      await pumpKai(tester, FakeKaiRepo());
      await tester.enterText(find.byKey(const Key('kai-input')), 'x' * 600);
      final field = tester.widget<TextField>(find.byKey(const Key('kai-input')));
      expect(field.maxLength, kaiMaxChars);
      expect(field.controller!.text.length, kaiMaxChars);
    });
  });

  group('USE-5: Kai is reachable from the main navigation', () {
    testWidgets('the Chat tab pins Kai on top and opens it', (tester) async {
      tester.view.physicalSize = const Size(1440, 2600);
      tester.view.devicePixelRatio = 3.0;
      addTearDown(tester.view.reset);
      final c = makeContainer(FakeChat(), FakeRealtime());
      final router = GoRouter(routes: [
        GoRoute(path: '/', builder: (_, __) => const MessagesScreen()),
        GoRoute(path: '/kai', builder: (_, __) => const Text('kai opened')),
      ]);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: c,
        child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
      ));
      await settle(tester);
      expect(find.text('Kai'), findsOneWidget);
      await tester.tap(find.text('Kai'));
      await settle(tester);
      expect(find.text('kai opened'), findsOneWidget);
    });
  });
}
