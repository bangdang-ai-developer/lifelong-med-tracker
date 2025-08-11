import React from 'react'
import {
  Box,
  Container,
  Grid,
  Card,
  CardContent,
  Typography,
  Button,
  IconButton,
  Paper,
  Avatar,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Chip,
  useTheme,
} from '@mui/material'
import {
  Add as AddIcon,
  CameraAlt as CameraIcon,
  Assessment as ReportIcon,
  Warning as WarningIcon,
  Medication as MedicationIcon,
  Biotech as AntibioticIcon,
  Timeline as TimelineIcon,
} from '@mui/icons-material'
import { useAuth } from '../contexts/AuthContext'
import { useQuery } from '@tanstack/react-query'
import Layout from '../components/Layout'
import { medicationApi } from '../services/api'
import { format } from 'date-fns'
import Link from 'next/link'

export default function Dashboard() {
  const { user } = useAuth()
  const theme = useTheme()

  // Fetch recent medications
  const { data: recentMedications } = useQuery({
    queryKey: ['medications', 'recent'],
    queryFn: () => medicationApi.getMedicationCourses({ limit: 5 }),
    enabled: !!user,
  })

  // Fetch antibiotic summary
  const { data: antibioticSummary } = useQuery({
    queryKey: ['antibiotic-summary'],
    queryFn: () => medicationApi.getAntibioticSummary(),
    enabled: !!user,
  })

  if (!user) {
    return (
      <Layout>
        <Container maxWidth="lg">
          <Box sx={{ textAlign: 'center', py: 8 }}>
            <Typography variant="h3" gutterBottom>
              Welcome to Lifelong Medication Tracker
            </Typography>
            <Typography variant="body1" color="text.secondary" sx={{ mb: 4 }}>
              Track your medications, manage antibiotic stewardship, and generate doctor-ready reports
            </Typography>
            <Button
              variant="contained"
              size="large"
              component={Link}
              href="/auth/login"
            >
              Get Started
            </Button>
          </Box>
        </Container>
      </Layout>
    )
  }

  return (
    <Layout>
      <Container maxWidth="lg">
        {/* Welcome Section */}
        <Box sx={{ mb: 4 }}>
          <Typography variant="h4" gutterBottom>
            Welcome back, {user.full_name}
          </Typography>
          <Typography variant="body1" color="text.secondary">
            Here's your medication overview
          </Typography>
        </Box>

        {/* Quick Actions */}
        <Grid container spacing={3} sx={{ mb: 4 }}>
          <Grid item xs={12} sm={6} md={3}>
            <Card sx={{ textAlign: 'center', p: 2, cursor: 'pointer' }} component={Link} href="/medications/add">
              <Avatar sx={{ bgcolor: 'primary.main', mx: 'auto', mb: 2 }}>
                <AddIcon />
              </Avatar>
              <Typography variant="h6">Add Medication</Typography>
              <Typography variant="body2" color="text.secondary">
                Manually enter new medication
              </Typography>
            </Card>
          </Grid>

          <Grid item xs={12} sm={6} md={3}>
            <Card sx={{ textAlign: 'center', p: 2, cursor: 'pointer' }} component={Link} href="/scan">
              <Avatar sx={{ bgcolor: 'secondary.main', mx: 'auto', mb: 2 }}>
                <CameraIcon />
              </Avatar>
              <Typography variant="h6">Scan Invoice</Typography>
              <Typography variant="body2" color="text.secondary">
                Scan pharmacy invoice/prescription
              </Typography>
            </Card>
          </Grid>

          <Grid item xs={12} sm={6} md={3}>
            <Card sx={{ textAlign: 'center', p: 2, cursor: 'pointer' }} component={Link} href="/reports">
              <Avatar sx={{ bgcolor: 'success.main', mx: 'auto', mb: 2 }}>
                <ReportIcon />
              </Avatar>
              <Typography variant="h6">Generate Report</Typography>
              <Typography variant="body2" color="text.secondary">
                Create doctor-ready reports
              </Typography>
            </Card>
          </Grid>

          <Grid item xs={12} sm={6} md={3}>
            <Card sx={{ textAlign: 'center', p: 2, cursor: 'pointer' }} component={Link} href="/ai">
              <Avatar sx={{ bgcolor: 'info.main', mx: 'auto', mb: 2 }}>
                <MedicationIcon />
              </Avatar>
              <Typography variant="h6">Ask AI</Typography>
              <Typography variant="body2" color="text.secondary">
                Get drug information & answers
              </Typography>
            </Card>
          </Grid>
        </Grid>

        <Grid container spacing={3}>
          {/* Antibiotic Stewardship Summary */}
          <Grid item xs={12} md={4}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                  <AntibioticIcon color="primary" sx={{ mr: 1 }} />
                  <Typography variant="h6">Antibiotic Stewardship</Typography>
                </Box>
                
                {antibioticSummary && (
                  <>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Last 12 months
                    </Typography>
                    <Typography variant="h4" color="primary.main" gutterBottom>
                      {antibioticSummary.courses_last_12_months}
                    </Typography>
                    <Typography variant="body2" gutterBottom>
                      antibiotic courses
                    </Typography>

                    {antibioticSummary.overuse_alerts.length > 0 && (
                      <Box sx={{ mt: 2 }}>
                        <Chip
                          icon={<WarningIcon />}
                          label={`${antibioticSummary.overuse_alerts.length} alert(s)`}
                          color="warning"
                          size="small"
                        />
                      </Box>
                    )}

                    <Button
                      variant="outlined"
                      size="small"
                      sx={{ mt: 2 }}
                      component={Link}
                      href="/medications?filter=antibiotic"
                    >
                      View Details
                    </Button>
                  </>
                )}
              </CardContent>
            </Card>
          </Grid>

          {/* Recent Medications */}
          <Grid item xs={12} md={8}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
                  <Typography variant="h6">Recent Medications</Typography>
                  <Button
                    variant="outlined"
                    size="small"
                    component={Link}
                    href="/medications"
                  >
                    View All
                  </Button>
                </Box>

                {recentMedications && recentMedications.length > 0 ? (
                  <List disablePadding>
                    {recentMedications.map((medication: any) => (
                      <ListItem key={medication.id} divider>
                        <ListItemIcon>
                          {medication.is_antibiotic ? (
                            <AntibioticIcon color="warning" />
                          ) : (
                            <MedicationIcon color="primary" />
                          )}
                        </ListItemIcon>
                        <ListItemText
                          primary={medication.drug_name}
                          secondary={
                            <Box>
                              <Typography variant="body2" color="text.secondary">
                                Started: {format(new Date(medication.start_date), 'MMM dd, yyyy')}
                              </Typography>
                              {medication.is_antibiotic && (
                                <Chip
                                  label="Antibiotic"
                                  size="small"
                                  color="warning"
                                  variant="outlined"
                                  sx={{ mt: 0.5 }}
                                />
                              )}
                            </Box>
                          }
                        />
                      </ListItem>
                    ))}
                  </List>
                ) : (
                  <Box sx={{ textAlign: 'center', py: 4 }}>
                    <Typography variant="body2" color="text.secondary">
                      No medications recorded yet
                    </Typography>
                  </Box>
                )}
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      </Container>
    </Layout>
  )
}