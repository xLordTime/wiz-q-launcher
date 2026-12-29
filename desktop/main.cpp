#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickWindow>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>
#include <QTimer>
#include <QEvent>
#include <QElapsedTimer>
#include <QDir>

extern "C" char *wiz_dispatch(const char *);
extern "C" void wiz_free(char *);

// Qt owns transport and rendering. Rust owns selection, filtering and scheduling.
class Bridge final : public QObject {
    Q_OBJECT
    QProcess service;
    QTimer pause;
    bool notice = false;
    QElapsedTimer idle;
    bool eventFilter(QObject *, QEvent *event) override {
        switch (event->type()) {
            case QEvent::KeyPress: case QEvent::MouseButtonPress:
            case QEvent::Wheel: case QEvent::TouchBegin: case QEvent::MouseMove:
                idle.restart();
                break;
            default: break;
        }
        return false;
    }

    void send(const QJsonObject &obj) {
        service.write(QJsonDocument(obj).toJson(QJsonDocument::Compact) + '\n');
    }
    void dispatch(const QJsonObject &event) {
        auto bytes = QJsonDocument(event).toJson(QJsonDocument::Compact);
        char *reply = wiz_dispatch(bytes.constData());
        auto patch = QJsonDocument::fromJson(reply).object();
        wiz_free(reply);
        if (patch.contains("after")) pause.start(patch.take("after").toInt());
        if (patch.contains("send")) {
            send(patch.take("send").toObject());
        }
        emit changed(patch.toVariantMap());
    }
    void receive() {
        while (service.canReadLine()) {
            auto msg = QJsonDocument::fromJson(service.readLine()).object();
            auto op = msg["op"].toString();
            if (op == "unlocked") {
                idle.restart();
                emit changed({{"locked",false},{"status","Bereit"}});
            } else if (op == "visible") {
                emit changed({{"toolsVisible", true}});
            } else if (op == "locked" || op == "notice") {
                notice = op == "notice";
                if (notice) dispatch({{"op","offline"}});
                emit changed({{"windowsUnlock", msg["windows"].toBool()}, {"locked", !notice}, {"status", msg["message"].toString("Profil entsperren")}});
            } else if (op == "edited" || op == "profile" || op == "complete" || op == "clients") {
                if (op == "profile") idle.restart();
                dispatch(msg);
            }
        }
    }
public:
    Q_INVOKABLE int idleMinutes() const { return int(idle.elapsed()/60000); }
    Q_INVOKABLE void lockVault() { send({{"op","lock"}}); }
    Bridge() {
        idle.start();
        QCoreApplication::instance()->installEventFilter(this);
        pause.setSingleShot(true);
        pause.setTimerType(Qt::PreciseTimer);
        connect(&pause, &QTimer::timeout, this, [this]{dispatch({{"op","resume"}});});
        connect(&service, &QProcess::readyReadStandardOutput, this, &Bridge::receive);
        connect(&service, &QProcess::finished, this, [this]{
            receive();
            pause.stop();
            if (!notice) dispatch({{"op","offline"}});
        });
        connect(&service, &QProcess::errorOccurred, this, [this](QProcess::ProcessError e){
            if (e == QProcess::FailedToStart) emit changed({{"status","Profildienst fehlt."}});
        });
    }
    void smoke() {
        dispatch(QJsonDocument::fromJson(R"({"op":"profile","regions":["de","us"],"languages":["","de"],"accounts":[{"id":"1","name":"Test","region":"de","time":"1h 20m","group":"Gruppe","steam":false}]})").object());
        action({{"op","toggle"},{"id","1"}});
    }
    void start() {
        const auto dir = QCoreApplication::applicationDirPath();
        service.setWorkingDirectory(dir);
#ifdef Q_OS_WIN
        service.setCreateProcessArgumentsModifier([](QProcess::CreateProcessArguments *args){
            args->flags |= 0x08000000; // CREATE_NO_WINDOW for the console service
        });
        service.start(dir + "/service/WizQService.exe", {"--desktop-service"});
#else
        service.start(dir + "/service/wizq-service", {"--desktop-service"});
#endif
    }
    ~Bridge() override {
        service.disconnect(this);
        service.closeWriteChannel();
        if (service.state() != QProcess::NotRunning) service.waitForFinished(5000);
    }
    Q_INVOKABLE void action(const QVariantMap &event) {
        static const QStringList allowed{"toggle","accounts","quick","search","clear","cancel"};
        if (allowed.contains(event.value("op").toString())) dispatch(QJsonObject::fromVariantMap(event));
    }
    Q_INVOKABLE void manage(const QVariantMap &job, const QVariantList &selection) {
        auto item = QJsonObject::fromVariantMap(job);
        const auto action = item["action"].toString();
        if (action == "rename" || action == "move" || action == "favorite") {
            item["op"] = "edit";
            send(item);
        } else {
            send({{"op","tools"},{"page",item},{"selection",QJsonValue::fromVariant(selection)}});
        }
    }
    Q_INVOKABLE void tools(const QString &page, const QVariantList &selection) {
        if (service.state() != QProcess::Running) {
            emit changed({{"ready",false},{"status","Profildienst beendet. Desktop neu öffnen."}});
            return;
        }
        send({{"op","tools"},{"page",page},{"selection",QJsonValue::fromVariant(selection)}});
    }
    Q_INVOKABLE void fullSetup() {
        auto root = QCoreApplication::applicationDirPath() + "/service";
#ifdef Q_OS_WIN
        bool ok = QDir(root).exists("pythonw.exe")
            ? QProcess::startDetached(root + "/pythonw.exe", {root + "/main.py"}, root)
            : QProcess::startDetached(root + "/WizQAdapter.exe", QStringList{}, root);
#else
        bool ok = QProcess::startDetached("python3", {root + "/main.py"}, root);
#endif
        if (ok) QCoreApplication::quit();
        else emit changed({{"status","Vollansicht konnte nicht gestartet werden."}});
    }
    Q_INVOKABLE void unlock(const QString &password) {
        send({{"op","unlock"},{"password",password}});
    }
signals:
    void changed(QVariantMap patch);
};

int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    app.setOrganizationName("WizQ");
    app.setApplicationName("WizQ Desktop");
    Bridge bridge;
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("desktop", &bridge);
    engine.load(QUrl("qrc:/Main.qml"));
    if (engine.rootObjects().isEmpty()) return 1;
    auto window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    if (app.arguments().contains("--smoke-test")) {
        bridge.smoke();
        QTimer::singleShot(400, &app, [&]{
            app.exit(window && window->isExposed() && window->property("ready").toBool()
                     && window->property("selectedCount").toInt() == 1 ? 0 : 2);
        });
    } else bridge.start();
    return app.exec();
}
#include "main.moc"
