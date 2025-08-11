import React from 'react'
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs'
import { createNativeStackNavigator } from '@react-navigation/native-stack'
import { MaterialCommunityIcons } from '@expo/vector-icons'
import { useTheme } from 'react-native-paper'

// Screens
import DashboardScreen from '../screens/DashboardScreen'
import MedicationsScreen from '../screens/MedicationsScreen'
import ScanScreen from '../screens/ScanScreen'
import ReportsScreen from '../screens/ReportsScreen'
import AIScreen from '../screens/AIScreen'
import MedicationDetailsScreen from '../screens/MedicationDetailsScreen'
import AddMedicationScreen from '../screens/AddMedicationScreen'
import CreateReportScreen from '../screens/CreateReportScreen'
import SettingsScreen from '../screens/SettingsScreen'
import ProfileScreen from '../screens/ProfileScreen'

export type TabParamList = {
  Dashboard: undefined
  Medications: undefined
  Scan: undefined
  AI: undefined
  Reports: undefined
}

export type MainStackParamList = {
  Tabs: undefined
  MedicationDetails: { medicationId: number }
  AddMedication: undefined
  CreateReport: undefined
  Settings: undefined
  Profile: undefined
}

const Tab = createBottomTabNavigator<TabParamList>()
const Stack = createNativeStackNavigator<MainStackParamList>()

function TabNavigator() {
  const theme = useTheme()

  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        tabBarIcon: ({ focused, color, size }) => {
          let iconName: string

          switch (route.name) {
            case 'Dashboard':
              iconName = focused ? 'view-dashboard' : 'view-dashboard-outline'
              break
            case 'Medications':
              iconName = focused ? 'pill' : 'pill'
              break
            case 'Scan':
              iconName = focused ? 'camera' : 'camera-outline'
              break
            case 'AI':
              iconName = focused ? 'robot' : 'robot-outline'
              break
            case 'Reports':
              iconName = focused ? 'file-document' : 'file-document-outline'
              break
            default:
              iconName = 'circle'
          }

          return (
            <MaterialCommunityIcons
              name={iconName as any}
              size={size}
              color={color}
            />
          )
        },
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: 'gray',
        tabBarStyle: {
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.outline,
        },
        headerStyle: {
          backgroundColor: theme.colors.primary,
        },
        headerTintColor: '#fff',
        headerTitleStyle: {
          fontWeight: 'bold',
        },
      })}
    >
      <Tab.Screen 
        name="Dashboard" 
        component={DashboardScreen}
        options={{ title: 'Dashboard' }}
      />
      <Tab.Screen 
        name="Medications" 
        component={MedicationsScreen}
        options={{ title: 'Medications' }}
      />
      <Tab.Screen 
        name="Scan" 
        component={ScanScreen}
        options={{ title: 'Scan Invoice' }}
      />
      <Tab.Screen 
        name="AI" 
        component={AIScreen}
        options={{ title: 'AI Assistant' }}
      />
      <Tab.Screen 
        name="Reports" 
        component={ReportsScreen}
        options={{ title: 'Reports' }}
      />
    </Tab.Navigator>
  )
}

export default function MainNavigator() {
  const theme = useTheme()

  return (
    <Stack.Navigator
      screenOptions={{
        headerStyle: {
          backgroundColor: theme.colors.primary,
        },
        headerTintColor: '#fff',
        headerTitleStyle: {
          fontWeight: 'bold',
        },
      }}
    >
      <Stack.Screen 
        name="Tabs" 
        component={TabNavigator}
        options={{ headerShown: false }}
      />
      <Stack.Screen 
        name="MedicationDetails" 
        component={MedicationDetailsScreen}
        options={{ title: 'Medication Details' }}
      />
      <Stack.Screen 
        name="AddMedication" 
        component={AddMedicationScreen}
        options={{ title: 'Add Medication' }}
      />
      <Stack.Screen 
        name="CreateReport" 
        component={CreateReportScreen}
        options={{ title: 'Create Report' }}
      />
      <Stack.Screen 
        name="Settings" 
        component={SettingsScreen}
        options={{ title: 'Settings' }}
      />
      <Stack.Screen 
        name="Profile" 
        component={ProfileScreen}
        options={{ title: 'Profile' }}
      />
    </Stack.Navigator>
  )
}