#!/bin/bash

export $(grep -v '^#' .env | xargs)

LOG_DIR="/var/log"
BUCKET_NAME="$GCP_BUCKET_NAME"
TIMESTAMP=$(date +"%Y%m%d")
ARCHIVE_NAME="order_management_logs_$TIMESTAMP.tar.gz"
TMP_DIR="/tmp"
ARCHIVE_PATH="$TMP_DIR/$ARCHIVE_NAME"
YEAR=$(date +"%Y")
MONTH=$(date +"%m")

GCP_PATH="gs://$BUCKET_NAME/order_management/$YEAR/$MONTH/$ARCHIVE_NAME"

FILE_PATTERN="order_management.log*"

is_modified_today() {
    local file=$1
    if [ -e "$file" ]; then
        local file_date=$(date -r "$file" +"%Y%m%d")
        if [ "$file_date" == "$TIMESTAMP" ]; then
            return 0
        fi
    fi
    return 1
}

FILES_TO_ARCHIVE=()

for file in $LOG_DIR/$FILE_PATTERN; do
    if is_modified_today "$file"; then
        FILES_TO_ARCHIVE+=("$file")
    fi
done


if [ ${#FILES_TO_ARCHIVE[@]} -gt 0 ]; then
    tar -czf "$ARCHIVE_PATH" "${FILES_TO_ARCHIVE[@]}"

    gsutil cp "$ARCHIVE_PATH" "$GCP_PATH"

    rm "$ARCHIVE_PATH"
else
    echo "No log files modified today."
fi
