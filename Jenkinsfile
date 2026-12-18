// Advanced Alerts CI - smoke and regression.
//
// ASSUMPTIONS TO CONFIRM (not provided yet, so these are defaults you can change in the Jenkins UI or here):
//   * agent label  : parameter AGENT_LABEL (default: any agent). Works on Windows (bat) and Linux (sh).
//   * credentials  : three "Username with password" credentials with the IDs below. Jenkins masks their values in the log.
//   * Allure       : needs the "Allure Jenkins Plugin" and a configured Allure commandline tool; JUnit XML is always published.
// SAFETY: always --env staging (there is deliberately no prod option: the suite creates and deletes QA_AUTO_* records).
//         Runs are serial (no xdist): the suites share one QA unit per account and the QA_AUTO_ ownership registry.
//         Mutating security tests and the restricted-user fixture are opt-in and are NOT enabled here.
//         The agent must not sleep: a machine sleep shows up as ERR_NAME_NOT_RESOLVED setup errors or one very slow test.

def run(String cmd) { isUnix() ? sh(cmd) : bat(cmd) } 
// 👆 above function checks if the agent is unix or windows,
// if true it runs sh command else it runs bat command

pipeline {
    agent { label params.AGENT_LABEL ?: '' }

    parameters {
        choice(name: 'SUITE', choices: ['auto', 'smoke', 'regression'],
               description: 'auto = smoke on weekdays and regression on Saturday for scheduled runs; smoke when started by hand')
        string(name: 'AGENT_LABEL', defaultValue: '', description: 'Jenkins agent label (empty = any agent)')
        booleanParam(name: 'SWEEP_ORPHANS', defaultValue: false,
                     description: 'After the run, DELETE leftover QA_AUTO_ rules (dry run is always printed)')
        choice(name: 'WORKERS', choices: ['4', '1', '2', '6', '8'],
                description: 'Number of parallel Pytest workers')
    }

    triggers {
        // cron('H 6 * * 1-5\nH 1 * * 6')          // weekday smoke 06:xx, Saturday regression 01:xx
        cron('38 14 * * 1-5\nH 1 * * 6')          // weekday smoke 06:xx, Saturday regression 01:xx
    }

    options {
        timeout(time: 90, unit: 'MINUTES')       // regression is ~16 min when the machine stays awake
        timestamps()
        disableConcurrentBuilds()                // one run at a time against the shared QA records
        buildDiscarder(logRotator(numToKeepStr: '30'))
    }

    environment {
        ALERTS_KEEP_AWAKE = '1'                  // Windows agents: keep-awake session fixture (no effect elsewhere)
        PYTHONUTF8 = '1'
    }

    stages {
        stage('Setup') {
            steps {
                script {
                    dir('allure-results'){
                        deleteDir()
                    }
                    run('python -m venv .ci-venv')
                    run(isUnix() ? '.ci-venv/bin/pip install -r requirements.txt' : '.ci-venv\\Scripts\\python -m pip install -r requirements.txt')
                    run(isUnix() ? '.ci-venv/bin/python -m playwright install chromium' : '.ci-venv\\Scripts\\python -m playwright install chromium')
                }
            }
        }

        stage('Offline checks') {                // no network, no credentials: framework and mutation-guard unit tests
            steps {
                script { run(pytestCmd('Tests/functional/test_alerts_framework_unit.py -p no:cacheprovider -q')) }
            }
        }

        stage('Test Execution') {
            steps {
                withCredentials([
                    usernamePassword(credentialsId: 'trackofy-main', usernameVariable: 'TEST_USERNAME', passwordVariable: 'TEST_PASSWORD'),
                    usernamePassword(credentialsId: 'trackofy-adas', usernameVariable: 'ADAS_TEST_USERNAME', passwordVariable: 'ADAS_TEST_PASSWORD'),
                    usernamePassword(credentialsId: 'trackofy-can', usernameVariable: 'CAN_TEST_USERNAME', passwordVariable: 'CAN_TEST_PASSWORD'),
                ]) {
                    script {
                        def suite = chosenSuite()
                        def test_path = suite == 'smoke' ? 'Tests/Smoke' : 'Tests/positive'

                        echo "Running Suite: ${suite}"
                        echo "Parrallel Workers: ${params.WORKERS}"

                        run(pytestCmd(
                            "${test_path} -v --tb=short -p no:cacheprovider"
                        ))
                    }
                }
            }
        
    }
    }

    // post {
    //     always {
    //         junit allowEmptyResults: true, testResults: 'alerts-junit.xml'
    //         script {
    //             try { allure includeProperties: false, jdk: '', results: [[path: 'allure-results']] }
    //             catch (err) { echo "Allure plugin not available: ${err.message}" }
    //         }
    //         withCredentials([
    //             usernamePassword(credentialsId: 'trackofy-adas', usernameVariable: 'ADAS_TEST_USERNAME', passwordVariable: 'ADAS_TEST_PASSWORD'),
    //             usernamePassword(credentialsId: 'trackofy-can', usernameVariable: 'CAN_TEST_USERNAME', passwordVariable: 'CAN_TEST_PASSWORD'),
    //         ]) {
    //             script {
    //                 // dry run by default: lists QA_AUTO_ records a crashed run could have left behind
    //                 def python = isUnix() ? '.ci-venv/bin/python' : '.ci-venv\\Scripts\\python'
    //                 run("${python} -m Utils.alerts_cleanup ${params.SWEEP_ORPHANS ? '--apply' : ''}")
    //             }
    //         }
    //         archiveArtifacts artifacts: 'alerts-junit.xml', allowEmptyArchive: true
    //     }
    // }
    post {
    always {
        script {
            if (fileExists('allure-results')) {
                try {
                    allure(
                        includeProperties: false,
                        results: [[path: 'allure-results']]
                    )
                } catch (err) {
                    echo "Allure publishing failed: ${err.message}"
                }
            } else {
                echo 'No Allure results directory found.'
            }
        }
    }
}
}

String chosenSuite() {
    if (params.SUITE != 'auto') { return params.SUITE }
    boolean scheduled = currentBuild.getBuildCauses('hudson.triggers.TimerTrigger$TimerTriggerCause') ? true : false
    boolean saturday = new Date().format('u') == '6'
    return (scheduled && saturday) ? 'regression' : 'smoke'
}

String pytestCmd(String args) {
    def python = isUnix()
        ? '.ci-venv/bin/python'
        : '.ci-venv\\Scripts\\python.exe'

    return "${python} -m pytest ${args} -n ${params.WORKERS} --env staging --alluredir=allure-results"
}

