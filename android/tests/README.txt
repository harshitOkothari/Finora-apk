SmsFilterTest.java checks which text messages Finora may keep (bank alerts yes; chats, OTPs no).
Run it on a computer with a JDK (17+):
  javac -d out ../app/src/main/java/com/finora/app/SmsFilter.java SmsFilterTest.java && java -cp out com.finora.app.SmsFilterTest
