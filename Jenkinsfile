pipeline {
    agent any

    environment {
        PROJECT_NAME   = 'scaleton'
        CONTAINER_NAME = 'nivor-hosting-scaleton'
        APP_PORT       = '4009'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Build') {
            steps {
                sh "docker compose -p ${PROJECT_NAME} build"
            }
        }

        stage('Deploy') {
            steps {
                sh """
                    docker rm -f ${CONTAINER_NAME} || true
                    docker compose -p ${PROJECT_NAME} up -d --remove-orphans
                """
            }
        }

        stage('Verify') {
            steps {
                sh """
                    sleep 3
                    docker ps --filter "name=${CONTAINER_NAME}" --filter "status=running" | grep -q ${CONTAINER_NAME}
                    curl -fsS http://127.0.0.1:${APP_PORT}/ > /dev/null
                """
            }
        }
    }

    post {
        success {
            echo "Deploy ${PROJECT_NAME} (${CONTAINER_NAME}) berhasil di port ${APP_PORT}."
        }
        failure {
            echo "Deploy ${PROJECT_NAME} gagal. Cek log container:"
            sh "docker logs --tail 50 ${CONTAINER_NAME} || true"
        }
        always {
            sh 'docker image prune -f || true'
        }
    }
}
