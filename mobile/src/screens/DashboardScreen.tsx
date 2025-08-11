import React from 'react'
import { View, ScrollView, StyleSheet } from 'react-native'
import {
  Card,
  Title,
  Paragraph,
  Button,
  Chip,
  List,
  Avatar,
  Text,
  useTheme,
} from 'react-native-paper'
import { useNavigation } from '@react-navigation/native'
import { useQuery } from '@tanstack/react-query'
import { useAuth } from '../contexts/AuthContext'
import { medicationApi } from '../services/api'
import { format } from 'date-fns'
import { MaterialCommunityIcons } from '@expo/vector-icons'

export default function DashboardScreen() {
  const { user } = useAuth()
  const navigation = useNavigation()
  const theme = useTheme()

  // Fetch recent medications
  const { data: recentMedications, isLoading: medicationsLoading } = useQuery({
    queryKey: ['medications', 'recent'],
    queryFn: () => medicationApi.getMedicationCourses({ limit: 5 }),
    enabled: !!user,
  })

  // Fetch antibiotic summary
  const { data: antibioticSummary, isLoading: antibioticLoading } = useQuery({
    queryKey: ['antibiotic-summary'],
    queryFn: () => medicationApi.getAntibioticSummary(),
    enabled: !!user,
  })

  const quickActions = [
    {
      title: 'Add Medication',
      subtitle: 'Manually enter new medication',
      icon: 'pill-plus',
      color: theme.colors.primary,
      onPress: () => navigation.navigate('AddMedication' as never),
    },
    {
      title: 'Scan Invoice',
      subtitle: 'Scan pharmacy receipt',
      icon: 'camera-plus',
      color: theme.colors.secondary,
      onPress: () => navigation.navigate('Scan' as never),
    },
    {
      title: 'Ask AI',
      subtitle: 'Get drug information',
      icon: 'robot',
      color: theme.colors.tertiary,
      onPress: () => navigation.navigate('AI' as never),
    },
    {
      title: 'Create Report',
      subtitle: 'Generate doctor report',
      icon: 'file-document-plus',
      color: theme.colors.primary,
      onPress: () => navigation.navigate('CreateReport' as never),
    },
  ]

  return (
    <ScrollView style={styles.container}>
      {/* Welcome Section */}
      <Card style={styles.welcomeCard}>
        <Card.Content>
          <Title>Welcome back, {user?.full_name}</Title>
          <Paragraph>Here's your medication overview</Paragraph>
        </Card.Content>
      </Card>

      {/* Quick Actions */}
      <View style={styles.section}>
        <Title style={styles.sectionTitle}>Quick Actions</Title>
        <View style={styles.actionsGrid}>
          {quickActions.map((action, index) => (
            <Card key={index} style={styles.actionCard} onPress={action.onPress}>
              <Card.Content style={styles.actionContent}>
                <Avatar.Icon
                  size={48}
                  icon={action.icon}
                  style={{ backgroundColor: action.color }}
                />
                <Text variant="titleSmall" style={styles.actionTitle}>
                  {action.title}
                </Text>
                <Text variant="bodySmall" style={styles.actionSubtitle}>
                  {action.subtitle}
                </Text>
              </Card.Content>
            </Card>
          ))}
        </View>
      </View>

      {/* Antibiotic Stewardship */}
      {antibioticSummary && (
        <Card style={styles.card}>
          <Card.Content>
            <View style={styles.cardHeader}>
              <MaterialCommunityIcons
                name="bacteria"
                size={24}
                color={theme.colors.primary}
              />
              <Title style={styles.cardTitle}>Antibiotic Stewardship</Title>
            </View>
            
            <View style={styles.statsRow}>
              <View style={styles.statItem}>
                <Text variant="headlineMedium" style={{ color: theme.colors.primary }}>
                  {antibioticSummary.courses_last_12_months}
                </Text>
                <Text variant="bodySmall">courses (12 months)</Text>
              </View>
              
              <View style={styles.statItem}>
                <Text variant="headlineMedium" style={{ color: theme.colors.secondary }}>
                  {antibioticSummary.courses_last_6_months}
                </Text>
                <Text variant="bodySmall">courses (6 months)</Text>
              </View>
            </View>

            {antibioticSummary.overuse_alerts.length > 0 && (
              <View style={styles.alertsContainer}>
                <Chip
                  icon="alert"
                  mode="outlined"
                  textStyle={{ color: theme.colors.error }}
                >
                  {antibioticSummary.overuse_alerts.length} alert(s)
                </Chip>
              </View>
            )}

            <Button
              mode="outlined"
              onPress={() => navigation.navigate('Medications' as never)}
              style={styles.viewMoreButton}
            >
              View Details
            </Button>
          </Card.Content>
        </Card>
      )}

      {/* Recent Medications */}
      <Card style={styles.card}>
        <Card.Content>
          <View style={styles.cardHeader}>
            <MaterialCommunityIcons
              name="pill"
              size={24}
              color={theme.colors.primary}
            />
            <Title style={styles.cardTitle}>Recent Medications</Title>
          </View>

          {recentMedications && recentMedications.length > 0 ? (
            <>
              {recentMedications.slice(0, 3).map((medication: any) => (
                <List.Item
                  key={medication.id}
                  title={medication.drug_name}
                  description={`Started: ${format(new Date(medication.start_date), 'MMM dd, yyyy')}`}
                  left={(props) => (
                    <Avatar.Icon
                      {...props}
                      icon={medication.is_antibiotic ? 'bacteria' : 'pill'}
                      style={{
                        backgroundColor: medication.is_antibiotic
                          ? theme.colors.secondary
                          : theme.colors.primary,
                      }}
                    />
                  )}
                  right={(props) =>
                    medication.is_antibiotic ? (
                      <Chip mode="outlined" compact>
                        Antibiotic
                      </Chip>
                    ) : null
                  }
                  onPress={() =>
                    navigation.navigate('MedicationDetails' as never, {
                      medicationId: medication.id,
                    } as never)
                  }
                />
              ))}
              
              <Button
                mode="outlined"
                onPress={() => navigation.navigate('Medications' as never)}
                style={styles.viewMoreButton}
              >
                View All Medications
              </Button>
            </>
          ) : (
            <View style={styles.emptyState}>
              <MaterialCommunityIcons
                name="pill-off"
                size={48}
                color={theme.colors.outline}
              />
              <Paragraph style={styles.emptyText}>
                No medications recorded yet
              </Paragraph>
              <Button
                mode="contained"
                onPress={() => navigation.navigate('AddMedication' as never)}
              >
                Add Your First Medication
              </Button>
            </View>
          )}
        </Card.Content>
      </Card>
    </ScrollView>
  )
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f5',
  },
  welcomeCard: {
    margin: 16,
    elevation: 2,
  },
  section: {
    margin: 16,
  },
  sectionTitle: {
    marginBottom: 12,
  },
  actionsGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
  },
  actionCard: {
    width: '48%',
    marginBottom: 12,
    elevation: 2,
  },
  actionContent: {
    alignItems: 'center',
    paddingVertical: 16,
  },
  actionTitle: {
    marginTop: 8,
    textAlign: 'center',
  },
  actionSubtitle: {
    marginTop: 4,
    textAlign: 'center',
    opacity: 0.7,
  },
  card: {
    margin: 16,
    elevation: 2,
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 16,
  },
  cardTitle: {
    marginLeft: 8,
    fontSize: 18,
  },
  statsRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    marginBottom: 16,
  },
  statItem: {
    alignItems: 'center',
  },
  alertsContainer: {
    marginBottom: 16,
  },
  viewMoreButton: {
    marginTop: 8,
  },
  emptyState: {
    alignItems: 'center',
    paddingVertical: 32,
  },
  emptyText: {
    marginVertical: 16,
    textAlign: 'center',
    opacity: 0.7,
  },
})