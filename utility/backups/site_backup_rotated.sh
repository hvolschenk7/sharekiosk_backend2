#!/bin/bash

###########################
####### LOAD CONFIG #######
###########################

while [ $# -gt 0 ]; do
        case $1 in
                -c)
                        CONFIG_FILE_PATH="$2"
                        shift 2
                        ;;
                *)
                        ${ECHO} "Unknown Option \"$1\"" 1>&2
                        exit 2
                        ;;
        esac
done

if [ -z $CONFIG_FILE_PATH ] ; then
        SCRIPTPATH=$(cd ${0%/*} && pwd -P)
        CONFIG_FILE_PATH="${SCRIPTPATH}/site_backup.config"
fi

if [ ! -r ${CONFIG_FILE_PATH} ] ; then
        echo "Could not load config file from ${CONFIG_FILE_PATH}" 1>&2
        exit 1
fi

source "${CONFIG_FILE_PATH}"

###########################
#### PRE-BACKUP CHECKS ####
###########################

# Make sure we're running as the required backup user
if [ "$BACKUP_USER" != "" -a "$(id -un)" != "$BACKUP_USER" ] ; then
    echo "This script must be run as $BACKUP_USER. Exiting." 1>&2
    exit 1
fi


###########################
#### START THE BACKUPS ####
###########################

function perform_backups()
{
    SUFFIX=$1
    FINAL_BACKUP_DIR=$BACKUP_DIR"`date +\%Y-\%m-\%d`$SUFFIX/"

    echo "Making backup directory in $FINAL_BACKUP_DIR"

    if ! mkdir -p $FINAL_BACKUP_DIR; then
        echo "Cannot create backup directory in $FINAL_BACKUP_DIR. Go and fix it!" 1>&2
        exit 1;
    fi;

    ###########################
    ###### SITE BACKUPS #######
    ###########################

    echo -e "\n\nPerforming site backups"
    echo -e "--------------------------------------------\n"

    echo "Backup of media files"

    rsync -a --delete $SITE_ROOT_DIR"sharekiosk_backend/media/" $FINAL_BACKUP_DIR"media/"

    echo -e "\nAll site backups complete!"
}


DAY_OF_MONTH=`date +%d`
DAY_OF_WEEK=`date +%u` #1-7 (Monday-Sunday)

if [ $DAY_OF_MONTH -eq 1 ];
then
    # MONTHLY BACKUPS
    perform_backups "-monthly"
elif [ $DAY_OF_WEEK -eq $DAY_OF_WEEK_TO_KEEP ];
then
    # WEEKLY BACKUPS
    perform_backups "-weekly"
else
    # DAILY BACKUPS
    perform_backups "-daily"
fi

# Delete all expired monthly directories
find $BACKUP_DIR -maxdepth 1 -mtime +31 -name "*-monthly" -exec rm -rf '{}' ';'

# Delete all expired weekly directories
EXPIRED_DAYS=`expr $(($WEEKS_TO_KEEP * 7))`
find $BACKUP_DIR -maxdepth 1 -mtime +$EXPIRED_DAYS -name "*-weekly" -exec rm -rf '{}' ';'

# Delete daily backups older than DAYS_TO_KEEP
find $BACKUP_DIR -maxdepth 1 -mtime +$DAYS_TO_KEEP -name "*-daily" -exec rm -rf '{}' ';'
